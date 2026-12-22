import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from src.experiment import ExperimentRecorder
from src.extraction_pipeline import run_document
from src.validator import validate_triples


def item(sources=None):
    return {'subject': '공공기관', 'predicate': '적용된다', 'object': '지침',
            'source_ids': ['S001'] if sources is None else sources}


class ExtractionTests(unittest.TestCase):
    def test_aliases_and_duplicate(self):
        mapping = {'S001': 'v:main:1', 'S002': 'v:main:2'}
        raw = {'triples': [item(['S001', 'S002']), item(['S002', 'S001']),
                           item(['S999']), item([]), dict(item(), subject=' ')]}
        good, bad, dup = validate_triples(raw, mapping, 'v')
        self.assertEqual((len(good), len(bad), dup), (1, 3, 1))
        self.assertEqual(good[0].source_ids, ['v:main:1', 'v:main:2'])

    def test_invalid_envelope(self):
        with self.assertRaises(ValueError):
            validate_triples({'triples': {}}, {}, 'v')

    def test_both_documents_mock(self):
        with tempfile.TemporaryDirectory() as folder:
            recorder = ExperimentRecorder('MOCK_ONLY', root=Path(folder))
            calls = []
            def fake_chat(**kwargs):
                calls.append(kwargs)
                self.assertFalse(kwargs['think'])
                self.assertEqual(len(kwargs['messages']), 1)
                prompt = kwargs['messages'][0]['content']
                self.assertIn('[Source ID: S001]', prompt)
                self.assertIn('제28조', prompt)
                self.assertIn('<별표1>', prompt)
                return SimpleNamespace(message=SimpleNamespace(content=json.dumps({'triples': [item(), item(['S999'])]})),
                                       prompt_eval_count=123, eval_count=45, done_reason='stop', done=True)
            for version, count in [('20240906', 41), ('20260409', 43)]:
                metrics = run_document(Path(f'data/raw/guideline_{version}.txt'), recorder, chat=fake_chat)
                self.assertEqual(metrics['source_count'], count)
                self.assertEqual(metrics['valid_triple_count'], 1)
                self.assertEqual(metrics['invalid_triple_count'], 1)
                self.assertEqual(metrics['covered_source_count'], 1)
            recorder.finish()
            self.assertEqual(len(calls), 2)
            self.assertNotEqual(recorder.data['documents'][0]['graph']['triples'][0]['source_ids'],
                                recorder.data['documents'][1]['graph']['triples'][0]['source_ids'])

    def test_truncated_response_logged(self):
        with tempfile.TemporaryDirectory() as folder:
            recorder = ExperimentRecorder('MOCK_ONLY', root=Path(folder))
            def fake_chat(**kwargs):
                return SimpleNamespace(message=SimpleNamespace(content='{"triples": ['),
                                       prompt_eval_count=123, eval_count=45, done_reason='length', done=True)
            with self.assertRaises(RuntimeError):
                run_document(Path('data/raw/guideline_20260409.txt'), recorder, chat=fake_chat)
            self.assertEqual(recorder.data['llm_calls'][0]['status'], 'failed')
            self.assertEqual(recorder.data['llm_calls'][0]['raw_response'], '{"triples": [')
            self.assertEqual(recorder.data['documents'][0]['status'], 'failed')


if __name__ == '__main__':
    unittest.main()
