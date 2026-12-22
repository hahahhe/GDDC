import argparse
from collections import Counter
from pathlib import Path

from .document_parser import parse_document, annotate_document
from .experiment import ExperimentRecorder, write_json
from .extractor import extract_triples
from .llm import MODEL, OPTIONS
from .validator import validate_triples


def run_document(path, recorder, *, model=MODEL, options=None, chat=None):
    doc, units, gaps, warnings = parse_document(path, 'public_safety_guideline')
    original = path.read_bytes().decode('utf-8')
    annotated, mapping = annotate_document(original, units)
    version_id = doc.version_id
    out = recorder.path / version_id
    out.mkdir(parents=True, exist_ok=False)
    (out / 'annotated.txt').write_bytes(annotated.encode('utf-8'))
    write_json(out / 'document.json', doc.model_dump(mode='json'))
    write_json(out / 'source_units.json', [u.model_dump(mode='json') for u in units])
    write_json(out / 'source_mapping.json', mapping)
    write_json(out / 'source_gaps.json', gaps)
    record = {'document': doc.model_dump(mode='json'), 'warnings': warnings,
              'source_mapping': mapping, 'source_units': [u.model_dump(mode='json') for u in units],
              'status': 'running'}
    recorder.record(record)
    try:
        raw = extract_triples(annotated, recorder=recorder, version_id=version_id,
                              model=model, options=options, chat=chat)
        valid, invalid, duplicates = validate_triples(raw, mapping, version_id)
        triples = [t.model_dump(mode='json') for t in valid]
        entities = list(dict.fromkeys(e for t in valid for e in (t.subject, t.object)))
        predicates = list(dict.fromkeys(t.predicate for t in valid))
        counts = Counter(s for t in valid for s in t.source_ids)
        coverage = [{'source_id': u.source_id, 'section_type': u.metadata.section_type,
                     'triple_count': counts[u.source_id]} for u in units]
        uncovered = [r['source_id'] for r in coverage if not r['triple_count']]
        metrics = {'raw_triple_count': len(raw['triples']), 'valid_triple_count': len(valid),
                   'invalid_triple_count': len(invalid), 'duplicate_count': duplicates,
                   'entity_count': len(entities), 'predicate_count': len(predicates),
                   'source_count': len(units), 'covered_source_count': len(counts),
                   'source_coverage_ratio': len(counts)/len(units),
                   'llm_call_count': 1,
                   'input_tokens': recorder.data['llm_calls'][-1]['input_tokens'],
                   'output_tokens': recorder.data['llm_calls'][-1]['output_tokens'],
                   'llm_time_sec': recorder.data['llm_calls'][-1]['elapsed_sec']}
        graph = {'version_id': version_id, 'entities': entities, 'predicates': predicates,
                 'triples': triples}
        write_json(out / 'graph.json', graph)
        write_json(out / 'invalid_triples.json', invalid)
        write_json(out / 'source_coverage.json', coverage)
        record.update(status='completed', graph=graph, metrics=metrics,
                      invalid_triples=invalid, source_coverage=coverage,
                      uncovered_source_ids=uncovered)
        recorder.save()
        return metrics
    except Exception as error:
        record.update(status='failed', error={'type': type(error).__name__, 'message': str(error)})
        recorder.save()
        raise


def main():
    parser = argparse.ArgumentParser(description='Full-document joint extraction (one call per version)')
    parser.add_argument('--revision', choices=['24', '26', 'all'], default='26')
    parser.add_argument('--model', default=MODEL)
    parser.add_argument('--num-ctx', type=int, default=OPTIONS['num_ctx'])
    parser.add_argument('--num-predict', type=int, default=OPTIONS['num_predict'])
    args = parser.parse_args()
    if not 0 < args.num_predict < args.num_ctx:
        parser.error('Require 0 < num-predict < num-ctx')
    recorder = ExperimentRecorder('E1_Full_Document_Joint_Extraction')
    options = dict(OPTIONS, num_ctx=args.num_ctx, num_predict=args.num_predict)
    try:
        revisions = ['24', '26'] if args.revision == 'all' else [args.revision]
        for revision in revisions:
            print(f'Extracting {revision}...', flush=True)
            metrics = run_document(Path(f'data/raw/guideline_{revision}.txt'), recorder,
                                   model=args.model, options=options)
            print(metrics)
        recorder.finish()
    except Exception as error:
        recorder.fail(error)
        raise
    finally:
        print(f'Experiment: {recorder.path}')


if __name__ == '__main__':
    main()
