"""Source coverage and shared-entity projection. Version-local source IDs."""
from collections import defaultdict
from itertools import combinations
import networkx as nx
from .metrics import ratio


def source_label(u):
    m=u.get('metadata') or {}
    typ=m.get('section_type')
    if typ=='main': return f"제{m.get('article','?')}조 · {m.get('article_title') or ''}"
    if typ=='addendum': return f"부칙 {m.get('addendum_date','?')} 제{m.get('article','?')}조"
    if typ=='appendix': return f"별표{m.get('appendix_number','?')} · {m.get('appendix_title') or ''}"
    return u['source_id']


def source_analysis(record):
    if not record.sources_available or not record.graph_available:
        return {}, [], {}, []
    units={u['source_id']:u for u in record.sources}
    groups=defaultdict(list); entity_sources=defaultdict(set); unknown=[]
    multi=0; missing=0; invalid_ref_count=0
    for i,t in enumerate(record.triples):
        ids=set(t.get('source_ids') or [])
        known=ids & units.keys(); bad=ids-units.keys()
        if bad:
            unknown.append({'row_index':i,'triple_id':t.get('triple_id'),'unknown_source_ids':sorted(bad)})
        invalid_ref_count+=len(bad)
        missing+=not ids; multi+=len(known)>1
        for s in known:
            groups[s].append(t)
            for e in (t['subject'],t['object']): entity_sources[e].add(s)
    rows=[]
    for sid,u in units.items():
        ts=groups[sid]; txt=u.get('text'); n=len(txt) if isinstance(txt,str) else None
        rows.append(dict(source_id=sid,label=source_label(u),section=(u.get('metadata') or {}).get('section_type') or 'unknown',
                         triple_count=len(ts),entity_count=len({t[k] for t in ts for k in ('subject','object')}),
                         predicate_count=len({t['predicate'] for t in ts}),text_length=n,extraction_density=ratio(len(ts)*1000,n),covered=bool(ts)))
    covered=sum(r['covered'] for r in rows)
    summary=dict(total_sources=len(rows),covered_sources=covered,uncovered_sources=len(rows)-covered,source_coverage=ratio(covered,len(rows)),
                 multi_source_triples=multi,invalid_source_references=invalid_ref_count,triples_with_unknown_sources=len(unknown),triples_without_source_ids=missing)
    for section in sorted({r['section'] for r in rows}):
        rr=[r for r in rows if r['section']==section]
        summary[f'{section}_coverage']=ratio(sum(r['covered'] for r in rr),len(rr))
    return summary,rows,dict(entity_sources),unknown


def cross_source(record, excluded=(), entity_sources=None):
    if not record.sources_available or not record.graph_available:
        return {}, [], nx.Graph()
    if entity_sources is None:
        _,_,entity_sources,_=source_analysis(record)
    excluded=set(excluded)
    g=nx.Graph(); g.add_nodes_from(u['source_id'] for u in record.sources)
    all_entities={t[k] for t in record.triples for k in ('subject','object')}-excluded
    es={e:ids for e,ids in entity_sources.items() if e not in excluded}
    shared=[{'entity':e,'source_count':len(ids),'source_ids':sorted(ids)} for e,ids in es.items() if len(ids)>1]
    shared.sort(key=lambda x:(-x['source_count'],x['entity']))
    for r in shared:
        for a,b in combinations(r['source_ids'],2):
            if g.has_edge(a,b): g[a][b]['weight']+=1
            else: g.add_edge(a,b,weight=1)
    summary=dict(cross_source_entities=len(shared),cross_source_entity_ratio=ratio(len(shared),len(all_entities)),
                 source_pair_count=g.number_of_edges(),source_graph_components=nx.number_connected_components(g),
                 source_graph_largest_component=max((len(c) for c in nx.connected_components(g)),default=0))
    return summary,shared,g


def reachable(graph,source_id,hops):
    if source_id not in graph: return []
    return sorted(({'source_id':s,'hops':d} for s,d in nx.single_source_shortest_path_length(graph,source_id,cutoff=hops).items() if s!=source_id),key=lambda r:(r['hops'],r['source_id']))
