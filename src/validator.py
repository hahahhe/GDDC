from pydantic import ValidationError

from .models import ExtractedTriple, Triple


def validate_triples(raw, mapping, version_id):
    """Structural/provenance-ID validation only, not semantic entailment."""
    if not isinstance(raw, dict) or set(raw) != {'triples'} or not isinstance(raw['triples'], list):
        raise ValueError('Expected a JSON object with a triples list')
    valid, invalid = [], []
    seen = set()
    duplicates = 0
    for i, item in enumerate(raw['triples']):
        try:
            extracted = ExtractedTriple.model_validate(item)
            unknown = sorted(set(extracted.source_ids) - mapping.keys())
            if unknown:
                raise ValueError(f'Unknown Source IDs: {unknown}')
            source_ids = list(dict.fromkeys(mapping[s] for s in extracted.source_ids))
            key = (extracted.subject, extracted.predicate, extracted.object,
                   tuple(sorted(source_ids)))
            if key in seen:
                duplicates += 1
                continue
            triple = Triple(triple_id=f'{version_id}:T{len(valid)+1:04d}',
                            subject=extracted.subject, predicate=extracted.predicate,
                            object=extracted.object, source_ids=source_ids)
            valid.append(triple)
            seen.add(key)
        except (ValidationError, ValueError) as error:
            invalid.append({'index': i, 'triple': item, 'error': str(error)})
    return valid, invalid, duplicates
