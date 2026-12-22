import unittest
from copy import deepcopy
from evaluation.loader import load_experiment, hash_value
from evaluation.comparator import analyze, compare
from evaluation.metrics import inspect_triples
from evaluation.source_metrics import cross_source, reachable


def fixture():
    return {'experiment':{'name':'test','status':'completed'},'elapsed_sec':5,
            'documents':[{'document':{'version_id':'v1','sha256':'hash','revision_date':'2026-01-01'},
                'source_units':[{'source_id':f'v1:{i}','text':'abc','metadata':{'section_type':'main','article':str(i)}} for i in range(1,5)],
                'graph':{'version_id':'v1','triples':[
                    {'triple_id':'1','subject':'A','predicate':'p','object':'B','source_ids':['v1:1','v1:2']},
                    {'triple_id':'2','subject':'A','predicate':'p','object':'B','source_ids':['v1:3']},
                    {'triple_id':'3','subject':'B','predicate':'q','object':'C','source_ids':['v1:2']},
                    {'triple_id':'4','subject':'D','predicate':'r','object':'D','source_ids':['unknown']},
                    {'triple_id':'5','subject':'E','predicate':'s','object':'F','source_ids':[]} ]},
                'metrics':{'raw_triple_count':7,'invalid_triple_count':1,'duplicate_count':1},'invalid_triples':[{}]}],
            'llm_calls':[{'version_id':'v1','model':'m','options':{'temperature':0,'num_ctx':32,'num_predict':16},'think':False,'prompt':'p','schema':{'a':1},'elapsed_sec':4,'input_tokens':10,'output_tokens':20,'done_reason':'stop'}]}


class AnalyzerTests(unittest.TestCase):
    def setUp(self): self.record=load_experiment(fixture())[0]
    def test_extraction(self):
        r=analyze(self.record); self.assertEqual(r['extraction']['valid_triples'],5); self.assertEqual(r['extraction']['unique_spo'],4)
        self.assertAlmostEqual(r['extraction']['validation_pass_rate'],6/7); self.assertAlmostEqual(r['extraction']['retained_ratio'],5/7)
        self.assertEqual(r['overview']['tokens_per_triple'],4); self.assertFalse(r['overview']['thinking'])
    def test_sources(self):
        r=analyze(self.record); self.assertEqual(r['coverage']['covered_sources'],3); self.assertEqual(r['coverage']['source_coverage'],.75)
        self.assertEqual(r['coverage']['multi_source_triples'],1); self.assertEqual(r['coverage']['invalid_source_references'],1); self.assertEqual(r['coverage']['triples_without_source_ids'],1)
        self.assertEqual([x['triple_count'] for x in r['sources']],[1,2,1,0])
    def test_graph(self):
        r=analyze(self.record)['graph']; self.assertEqual(r['edges'],4); self.assertEqual(r['nodes'],6); self.assertEqual(r['components'],3); self.assertEqual(r['self_loops'],1); self.assertEqual(r['simple_edges'],3)
    def test_cross(self):
        summary,shared,g=cross_source(self.record); self.assertEqual(summary['cross_source_entities'],2); self.assertEqual(summary['source_pair_count'],3); self.assertEqual(g['v1:1']['v1:2']['weight'],2)
        self.assertEqual(len(reachable(g,'v1:1',1)),2)
        _,_,g=cross_source(self.record,excluded=['A','B']); self.assertEqual(g.number_of_edges(),0); self.assertEqual(len(g),4)
    def test_inspector(self):
        self.assertEqual([r['triple_id'] for r in inspect_triples(self.record,'a','v1:2')],['1']); self.assertEqual(inspect_triples(self.record,min_length=2),[])
    def test_empty_vs_missing_graph(self):
        d=fixture(); d['documents'][0]['graph']['triples']=[]; r=analyze(load_experiment(d)[0]); self.assertEqual(r['extraction']['valid_triples'],0); self.assertEqual(r['coverage']['source_coverage'],0); self.assertIsNone(r['structure']['subject']['mean'])
        del d['documents'][0]['graph']; r=analyze(load_experiment(d)[0]); self.assertIsNone(r['extraction']['valid_triples']); self.assertEqual(r['coverage'],{})
    def test_multiple_versions_and_call_scope(self):
        d=fixture(); second=deepcopy(d['documents'][0]); second['document']['version_id']='v2'; second['graph']['version_id']='v2'; d['documents'].append(second)
        a,b=load_experiment(d); self.assertEqual(len(a.calls),1); self.assertEqual(len(b.calls),0); self.assertNotEqual(a.label,b.label)
    def test_malformed(self):
        d=fixture(); d['documents'][0]['graph']['triples'][0]['subject']='';
        with self.assertRaises(ValueError): load_experiment(d)
        d=fixture(); d['documents'][0]['source_units'].append(d['documents'][0]['source_units'][0]);
        with self.assertRaises(ValueError): load_experiment(d)
    def test_comparison(self):
        a=analyze(self.record); b=deepcopy(a); b['label']='other'; b['extraction']['valid_triples']=10
        d=next(x for x in compare([a,b]) if x['metric']=='extraction.valid_triples'); self.assertEqual(d['relative_change_pct'],100)
        b['extraction']['valid_triples']=None; d=next(x for x in compare([a,b]) if x['metric']=='extraction.valid_triples'); self.assertIsNone(d['delta'])
    def test_api_settings_and_hash(self):
        d=fixture(); d['llm_calls'][0]['options']={'temperature':0,'max_completion_tokens':16,'reasoning_effort':'none'}
        a=analyze(load_experiment(d)[0])['overview']; self.assertEqual(a['max_output_tokens'],16); self.assertIsNone(a['context_window']); self.assertEqual(a['reasoning_effort'],'none')
        self.assertEqual(hash_value({'a':1,'b':2}),hash_value({'b':2,'a':1})); self.assertNotEqual(hash_value('p'),hash_value('p '))

if __name__=='__main__': unittest.main()
