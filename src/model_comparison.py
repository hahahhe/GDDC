"""Replay E1's exact prompt/schema with GPT-5.4. Run as src.model_comparison."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from time import perf_counter

from .experiment import ExperimentRecorder, write_json
from .models import ExtractionResponse
from .validator import validate_triples

MODEL = 'gpt-5.4-2026-03-05'


def run_comparison(baseline_path, *, model=MODEL, client=None):
    baseline_path = Path(baseline_path)
    baseline_bytes = baseline_path.read_bytes()
    baseline = json.loads(baseline_bytes)
    if baseline['experiment']['status'] != 'completed' or len(baseline['llm_calls']) != 1 or len(baseline['documents']) != 1:
        raise ValueError('Expected a completed single-document, single-call E1 log')
    old = baseline['llm_calls'][0]
    doc = baseline['documents'][0]
    version_id = doc['document']['version_id']
    if old['version_id'] != version_id or old['status'] != 'completed' or doc['status'] != 'completed':
        raise ValueError('Baseline version/status mismatch')
    if old['schema'] != ExtractionResponse.model_json_schema():
        raise ValueError('Current ExtractionResponse differs from E1; restore E1 models.py')
    if old['think'] is not False:
        raise ValueError('Expected non-thinking E1 baseline')
    prompt, schema = old['prompt'], old['schema']
    mapping, units = doc['source_mapping'], doc['source_units']
    if len(set(mapping.values())) != len(mapping) or set(mapping.values()) != {u['source_id'] for u in units}:
        raise ValueError('Baseline source mapping mismatch')
    recorder = ExperimentRecorder('E1_2_Model_Comparison')
    recorder.data['baseline'] = {
        'path': str(baseline_path), 'sha256': hashlib.sha256(baseline_bytes).hexdigest(),
        'experiment': baseline['experiment'], 'model': old['model'],
        'metrics': doc['metrics'], 'prompt_sha256': hashlib.sha256(prompt.encode('utf-8')).hexdigest(),
        'schema_identical': True, 'source_mapping_reused': True,
    }
    record = {k: doc[k] for k in ('document', 'warnings', 'source_mapping', 'source_units')}
    record['status'] = 'running'
    recorder.record(record)
    options = {'temperature': old['options']['temperature'],
               'max_completion_tokens': old['options']['num_predict'],
               'reasoning_effort': 'none'}
    call = {'stage': 'joint_extraction', 'version_id': version_id, 'model': model,
            'provider': 'openai', 'endpoint': 'chat.completions', 'options': options,
            'think': False, 'prompt': prompt, 'schema': schema, 'status': 'running',
            'strict_schema': True}
    recorder.data['llm_calls'].append(call)
    recorder.save()
    start = perf_counter()
    try:
        if client is None:
            from openai import OpenAI
            client = OpenAI(base_url='https://api.openai.com/v1', max_retries=0, timeout=1800)
        response = client.chat.completions.create(
            model=model, messages=[{'role': 'user', 'content': prompt}],
            response_format={'type': 'json_schema', 'json_schema': {
                'name': 'ExtractionResponse', 'strict': True, 'schema': schema}},
            **options, store=False, stream=False,
        )
        choice = response.choices[0]
        usage = response.usage
        call.update(response_id=response.id, actual_model=response.model,
                    raw_response=choice.message.content, refusal=choice.message.refusal,
                    input_tokens=usage.prompt_tokens if usage else None,
                    output_tokens=usage.completion_tokens if usage else None,
                    usage=usage.model_dump(mode='json') if usage else None,
                    done_reason=choice.finish_reason, done=choice.finish_reason == 'stop')
        if choice.finish_reason != 'stop' or choice.message.refusal or not choice.message.content:
            raise RuntimeError('Incomplete/refused/empty response; inspect experiment log')
        raw = json.loads(choice.message.content)
        call.update(parsed_response=raw, status='completed')
    except Exception as error:
        call.update(status='failed', error={'type': type(error).__name__, 'message': str(error)})
        record['status'] = 'failed'
        recorder.fail(error)
        print(f'Experiment: {recorder.path}')
        raise
    finally:
        call['elapsed_sec'] = round(perf_counter() - start, 6)
        recorder.save()
    try:
        valid, invalid, duplicates = validate_triples(raw, mapping, version_id)
        triples = [t.model_dump(mode='json') for t in valid]
        entities = list(dict.fromkeys(e for t in valid for e in (t.subject, t.object)))
        predicates = list(dict.fromkeys(t.predicate for t in valid))
        counts = Counter(s for t in valid for s in t.source_ids)
        coverage = [{'source_id': u['source_id'], 'section_type': u['metadata']['section_type'],
                     'triple_count': counts[u['source_id']]} for u in units]
        metrics = {'raw_triple_count': len(raw['triples']), 'valid_triple_count': len(valid),
                   'invalid_triple_count': len(invalid), 'duplicate_count': duplicates,
                   'entity_count': len(entities), 'predicate_count': len(predicates),
                   'source_count': len(units), 'covered_source_count': len(counts),
                   'source_coverage_ratio': len(counts)/len(units), 'llm_call_count': 1,
                   'input_tokens': call['input_tokens'], 'output_tokens': call['output_tokens'],
                   'llm_time_sec': call['elapsed_sec']}
        graph = {'version_id': version_id, 'entities': entities, 'predicates': predicates, 'triples': triples}
        out = recorder.path / version_id
        for name, value in [('document', doc['document']), ('source_units', units), ('source_mapping', mapping),
                            ('graph', graph), ('invalid_triples', invalid), ('source_coverage', coverage)]:
            write_json(out / f'{name}.json', value)
        record.update(status='completed', graph=graph, metrics=metrics, invalid_triples=invalid,
                      source_coverage=coverage, uncovered_source_ids=[r['source_id'] for r in coverage if not r['triple_count']])
        recorder.finish()
        print(json.dumps(metrics, ensure_ascii=False, indent=2))
        return recorder
    except Exception as error:
        record.update(status='failed', error={'type': type(error).__name__, 'message': str(error)})
        recorder.fail(error)
        raise
    finally:
        print(f'Experiment: {recorder.path}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', required=True, type=Path)
    parser.add_argument('--model', default=MODEL, choices=[MODEL, 'gpt-5.4-mini-2026-03-17'])
    args = parser.parse_args()
    run_comparison(args.baseline, model=args.model)


if __name__ == '__main__':
    main()
