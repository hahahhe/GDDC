"""Read GDDC logs. Each document revision becomes its own analysis record."""
from dataclasses import dataclass
from pathlib import Path
from typing import Any
import hashlib
import json


@dataclass
class ExperimentDocument:
    label: str
    filename: str
    experiment: dict
    document: dict
    calls: list[dict]
    elapsed_sec: float | None
    warnings: list[str]

    @property
    def graph_available(self):
        return isinstance(self.document.get('graph'), dict) and isinstance(self.document['graph'].get('triples'), list)

    @property
    def sources_available(self):
        return isinstance(self.document.get('source_units'), list)

    @property
    def triples(self):
        return self.document['graph']['triples'] if self.graph_available else []

    @property
    def sources(self):
        return self.document['source_units'] if self.sources_available else []


def hash_value(value):
    if value is None:
        return None
    # Preserve prompt bytes; canonicalize JSON schemas independently of key order.
    text = value if isinstance(value, str) else json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def load_experiment(source, filename=None, prefix=None):
    """Accept path, bytes, or parsed dict; return one record per document.

    Missing graph/source data are distinct from a measured empty graph.
    Malformed present data fail loudly rather than silently dropping rows.
    """
    if isinstance(source, dict):
        data = source
    elif isinstance(source, bytes):
        data = json.loads(source.decode('utf-8-sig'))
    else:
        path = Path(source)
        filename = filename or path.name
        data = json.loads(path.read_bytes().decode('utf-8-sig'))
    filename = filename or 'experiment.json'
    if not isinstance(data, dict) or not isinstance(data.get('documents'), list) or not data['documents']:
        raise ValueError('Expected GDDC experiment.json with non-empty documents list')
    exp = data.get('experiment') or {}
    if not isinstance(exp, dict):
        raise ValueError('experiment must be an object')
    calls = data.get('llm_calls') or []
    if not isinstance(calls, list) or any(not isinstance(c, dict) for c in calls):
        raise ValueError('llm_calls must be a list of objects')
    records = []
    for i, doc in enumerate(data['documents']):
        if not isinstance(doc, dict) or not isinstance(doc.get('document'), dict):
            raise ValueError(f'documents[{i}].document must be an object')
        info = doc['document']
        ver = info.get('version_id')
        warnings = [str(w) for w in (doc.get('warnings') or [])]
        graph = doc.get('graph')
        if graph is not None and (not isinstance(graph, dict) or not isinstance(graph.get('triples'), list)):
            raise ValueError(f'documents[{i}].graph.triples must be a list')
        if graph is not None and graph.get('version_id') and ver and graph['version_id'] != ver:
            raise ValueError(f'documents[{i}]: graph version does not match document')
        if graph is not None:
            for j, t in enumerate(graph['triples']):
                if not isinstance(t, dict) or any(not isinstance(t.get(k), str) or not t[k].strip() for k in ('subject','predicate','object')):
                    raise ValueError(f'documents[{i}].graph.triples[{j}]: invalid SPO')
                if 'source_ids' in t and (not isinstance(t['source_ids'], list) or any(not isinstance(s,str) or not s for s in t['source_ids'])):
                    raise ValueError(f'documents[{i}].graph.triples[{j}]: invalid source_ids')
        else:
            warnings.append('Graph missing: extraction/graph metrics unavailable.')
        units = doc.get('source_units')
        if units is not None:
            if not isinstance(units, list) or any(not isinstance(u,dict) or not isinstance(u.get('source_id'),str) or not u['source_id'] for u in units):
                raise ValueError(f'documents[{i}].source_units: invalid source_id or list')
            ids = [u['source_id'] for u in units]
            if len(ids) != len(set(ids)):
                raise ValueError(f'documents[{i}]: duplicate source IDs')
        else:
            warnings.append('Source units missing: coverage and source grounding unavailable.')
        selected = [c for c in calls if ver is not None and c.get('version_id') == ver]
        if len(data['documents']) == 1:
            selected += [c for c in calls if c.get('version_id') is None]
        elif any(c.get('version_id') is None for c in calls):
            warnings.append('Unscoped LLM calls excluded from per-document metrics.')
        label = f"{prefix or filename} | {exp.get('name','Unnamed')} | {info.get('revision_date',ver or 'unknown')} (doc {i+1})"
        records.append(ExperimentDocument(label, filename, exp, doc, selected, data.get('elapsed_sec'), warnings))
    return records
