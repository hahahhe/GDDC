"""Pure SPO graph: one directed edge per unique SPO, not per provenance record."""
from collections import Counter
import networkx as nx
from .metrics import ratio


def build_graph(triples):
    g=nx.MultiDiGraph()
    for t in triples:
        g.add_edge(t['subject'],t['object'],key=t['predicate'])
    return g


def graph_metrics(record):
    if not record.graph_available:
        return {}, [], []
    g=build_graph(record.triples)
    # Simple undirected non-loop projection for topology & neighbor degree.
    u=nx.Graph(g)
    u.remove_edges_from(list(nx.selfloop_edges(u)))
    sizes=sorted((len(c) for c in nx.connected_components(u)),reverse=True)
    n=g.number_of_nodes(); edges=g.number_of_edges()
    deg=sorted(({'entity':v,'degree':u.degree(v),'in_degree':g.in_degree(v),'out_degree':g.out_degree(v)} for v in g),key=lambda r:(-r['degree'],r['entity']))
    degree_total=sum(x['degree'] for x in deg)
    summary=dict(nodes=n,edges=edges,simple_edges=u.number_of_edges(),density=nx.density(u),
                 average_degree=ratio(degree_total,n),components=len(sizes),largest_component=max(sizes,default=0),
                 largest_component_ratio=ratio(max(sizes,default=0),n),leaf_node_ratio=ratio(sum(x['degree']==1 for x in deg),n),
                 self_loops=nx.number_of_selfloops(g),top5_degree_share=ratio(sum(x['degree'] for x in deg[:5]),degree_total))
    return summary,deg,sizes
