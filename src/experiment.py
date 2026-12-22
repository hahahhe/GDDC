"""
{
    "experiment": {
        "name": "D1_Document_Parsing",
        "created_at": "...",
        "status": "completed"
    },
    "documents": [
        {
            "document": {},
            "metrics": {},
            "warnings": [],
            "source_units": [],
            "gaps": [],
            "source_mapping": {}
        }
    ],
    "llm_calls": [],
    "elapsed_sec": 0.0
}
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


class ExperimentRecorder:
    def __init__(self, name: str, root=Path('experiments')):
        now = datetime.now(timezone.utc)
        self.path = root / f'{name}_{now:%Y%m%d_%H%M%S_%f}'
        self.path.mkdir(parents=True, exist_ok=False)
        self.start = perf_counter()
        self.data = {'experiment': {'name': name, 'created_at': now.isoformat(), 'status': 'running'},
                     'documents': [], 'llm_calls': []}
        self.save()

    def record(self, data):
        self.data['documents'].append(data)
        self.save()

    def save(self):
        write_json(self.path / 'experiment.json', self.data)

    def finish(self):
        self.data['experiment']['status'] = 'completed'
        self.data['elapsed_sec'] = round(perf_counter() - self.start, 6)
        self.save()

    def fail(self, error):
        self.data['experiment']['status'] = 'failed'
        self.data['error'] = {'type': type(error).__name__, 'message': str(error)}
        self.data['elapsed_sec'] = round(perf_counter() - self.start, 6)
        self.save()