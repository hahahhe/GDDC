"""Extraction, execution and literal-string statistics (no semantic judgement)."""
from collections import Counter
import numpy as np
from .loader import hash_value

FIELDS = ('subject','predicate','object')


def ratio(a,b):
    return a/b if a is not None and b else None


def common(values):
    if not values or any(v is None for v in values):
        return None
    return values[0] if all(v == values[0] for v in values) else values


def overview(record):
    d = record.document
    info = d['document']
    c = record.calls
    opts = [x.get('options') or {} for x in c]
    m = d.get('metrics') or {}
    def total(field, logged):
        vals = [x.get(field) for x in c]
        return sum(vals) if vals and all(isinstance(v,(int,float)) for v in vals) else m.get(logged)
    def combined_hash(field):
        vals = [hash_value(x.get(field)) for x in c]
        return common(vals)
    return dict(model=common([x.get('actual_model') or x.get('model') for x in c]),
        provider=common([x.get('provider') or ('ollama' if x.get('host') else None) for x in c]),
        experiment_status=record.experiment.get('status'), document_status=d.get('status'),
        revision_date=info.get('revision_date'), version_id=info.get('version_id'), document_hash=info.get('sha256'),
        prompt_hash=combined_hash('prompt'), schema_hash=combined_hash('schema'),
        source_mapping_hash=hash_value(d.get('source_mapping')), source_units_hash=hash_value(record.sources) if record.sources_available else None,
        temperature=common([o.get('temperature') for o in opts]), context_window=common([o.get('num_ctx') for o in opts]),
        max_output_tokens=common([o.get('num_predict',o.get('max_completion_tokens')) for o in opts]),
        thinking=common([x.get('think') for x in c]), reasoning_effort=common([o.get('reasoning_effort') for o in opts]),
        finish_reason=common([x.get('done_reason') for x in c]),
        llm_calls=len(c) if c else m.get('llm_call_count'), input_tokens=total('input_tokens','input_tokens'),
        output_tokens=total('output_tokens','output_tokens'), llm_time_sec=total('elapsed_sec','llm_time_sec'),
        run_time_sec=record.elapsed_sec)


def extraction(record):
    m=record.document.get('metrics') or {}
    t=record.triples
    valid=len(t) if record.graph_available else None
    raw=m.get('raw_triple_count')
    invalid=m.get('invalid_triple_count')
    if invalid is None and isinstance(record.document.get('invalid_triples'),list):
        invalid=len(record.document['invalid_triples'])
    duplicate=m.get('duplicate_count')
    result=dict(raw_triples=raw, valid_triples=valid, invalid_triples=invalid, duplicate_triples=duplicate,
        validation_pass_rate=ratio(raw-invalid,raw) if raw is not None and invalid is not None else None,
        retained_ratio=ratio(valid,raw))
    for k in ('unique_spo','unique_entities','unique_subjects','unique_objects','unique_predicates','predicate_uniqueness'):
        result[k]=None
    if record.graph_available:
        s={x['subject'] for x in t}; o={x['object'] for x in t}; p={x['predicate'] for x in t}
        result.update(unique_spo=len({tuple(x[k] for k in FIELDS) for x in t}),unique_entities=len(s|o),unique_subjects=len(s),unique_objects=len(o),unique_predicates=len(p),predicate_uniqueness=ratio(len(p),valid))
    return result


def structure(record, threshold=40):
    if not record.graph_available:
        return {}
    out={}
    for field in FIELDS:
        values=[t[field] for t in record.triples]; sizes=[len(v) for v in values]
        out[field]={'count':len(sizes),'mean':float(np.mean(sizes)) if sizes else None,
                    'median':float(np.median(sizes)) if sizes else None,'min':min(sizes,default=None),'max':max(sizes,default=None),
                    'std':float(np.std(sizes)) if sizes else None,'p90':float(np.percentile(sizes,90)) if sizes else None,
                    'threshold':threshold,'at_least_threshold':sum(v>=threshold for v in sizes),'threshold_ratio':ratio(sum(v>=threshold for v in sizes),len(sizes)),
                    'lengths':sizes,'frequency':dict(Counter(values).most_common())}
    return out


def inspect_triples(record, query='', source_id=None, field='predicate', min_length=0):
    if field not in FIELDS:
        raise ValueError('Unknown SPO field')
    needle=query.casefold()
    result=[]
    for i,t in enumerate(record.triples):
        if source_id and source_id not in (t.get('source_ids') or []):
            continue
        if len(t[field])<min_length:
            continue
        if needle and needle not in ' '.join([str(t.get('triple_id','')),*(t[k] for k in FIELDS),*(t.get('source_ids') or [])]).casefold():
            continue
        result.append({'row_index':i,'triple_id':t.get('triple_id',f'row {i+1}'),**{k:t[k] for k in FIELDS},'source_ids':t.get('source_ids',[]),'length':len(t[field])})
    return sorted(result,key=lambda x:-x['length'])
