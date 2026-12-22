"""Reusable analysis and baseline deltas."""
from .metrics import overview, extraction, structure, ratio
from .graph_metrics import graph_metrics
from .source_metrics import source_analysis, cross_source


def analyze(record, threshold=40):
    ov=overview(record); ex=extraction(record); st=structure(record,threshold)
    graph,degree,components=graph_metrics(record)
    coverage,sources,es,unknown=source_analysis(record)
    cross,shared,_=cross_source(record,entity_sources=es)
    ov['tokens_per_triple']=ratio(ov['output_tokens'],ex['valid_triples'])
    ov['time_per_triple']=ratio(ov['llm_time_sec'],ex['valid_triples'])
    warnings=list(record.warnings)
    logged=record.document.get('metrics') or {}
    for logged_key,actual in [('valid_triple_count',ex['valid_triples']),('entity_count',ex['unique_entities']),('predicate_count',ex['unique_predicates']),('covered_source_count',coverage.get('covered_sources'))]:
        if logged.get(logged_key) is not None and actual is not None and logged[logged_key]!=actual:
            warnings.append(f'{logged_key}: logged={logged[logged_key]}, recalculated={actual}')
    if coverage.get('triples_with_unknown_sources') or coverage.get('triples_without_source_ids'):
        warnings.append('Some triples have missing/unknown source references; coverage uses known IDs only.')
    return dict(label=record.label,overview=ov,extraction=ex,structure=st,coverage=coverage,sources=sources,
                graph=graph,degree=degree,component_sizes=components,cross_source=cross,shared_entities=shared,
                unknown_sources=unknown,warnings=warnings)


def flatten(report):
    row={}
    for group in ('overview','extraction','coverage','graph','cross_source'):
        row.update({f'{group}.{k}':v for k,v in report[group].items()})
    for field,stats in report['structure'].items():
        row.update({f'structure.{field}.{k}':v for k,v in stats.items() if k not in ('lengths','frequency')})
    return row


def compare(reports, baseline=0):
    """Return long-form numeric deltas; missing or zero denominators stay None."""
    if not reports: return []
    base=flatten(reports[baseline]); out=[]
    for i,r in enumerate(reports):
        if i==baseline: continue
        values=flatten(r)
        for k in sorted(base.keys()|values.keys()):
            a,b=base.get(k),values.get(k)
            numeric=lambda x:isinstance(x,(int,float)) and not isinstance(x,bool)
            if not (numeric(a) or numeric(b)): continue
            delta=b-a if numeric(a) and numeric(b) else None
            out.append(dict(experiment=r['label'],metric=k,baseline=a if numeric(a) else None,value=b if numeric(b) else None,
                            delta=delta,relative_change_pct=100*delta/a if delta is not None and a!=0 else None))
    return out
