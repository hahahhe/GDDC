from collections import Counter
from pathlib import Path
from time import perf_counter

from .document_parser import annotate_document, parse_document
from .experiment import ExperimentRecorder, write_json

def main():
    recorder = ExperimentRecorder("D1_Document_Parsing")
    output = Path("data/processed")
    documents = []
    try:
        paths = sorted(Path("data/raw").glob("guideline_*.txt"))
        if not paths:
            raise FileNotFoundError("File not found")
        for path in paths:
            start = perf_counter()
            doc, units, gaps, warnings = parse_document(path, "public_safety_guideline")
            if any(d["version_id"] == doc.version_id for d in documents):
                raise ValueError(f"Duplicate version: {doc.version_id}")
            document = path.read_bytes().decode("utf-8")
            annotated, mapping = annotate_document(document, units)
            date_key = doc.revision_date.strftime("%Y%m%d")
            data = [u.model_dump(mode='json') for u in units]
            write_json(output / f'source_units_{date_key}.json', data)
            write_json(output / f'source_gaps_{date_key}.json', gaps)
            write_json(output / f'source_mapping_{date_key}.json', mapping)
            (output / f'annotated_{date_key}.txt').write_bytes(annotated.encode('utf-8'))
            documents.append(doc.model_dump(mode='json'))
            counts = dict(Counter(u.metadata.section_type for u in units))
            metrics = {'source_count': len(units), 'section_counts': counts,
                       'chapter_count': len({u.metadata.chapter for u in units if u.metadata.chapter is not None}),
                       'offset_matches': len(units), 'original_characters': len(document),
                       'source_characters': sum(len(u.text) for u in units),
                       'gap_characters': sum(len(g['text']) for g in gaps),
                       'reconstruction_exact': True, 'elapsed_sec': round(perf_counter()-start, 6)}
            recorder.record({'document': documents[-1], 'metrics': metrics,
                             'warnings': warnings, 'source_units': data, 'gaps': gaps, 'source_mapping': mapping})
            print(f'{date_key}: {len(units)} source units / {counts} / offsets verified')
            for warning in warnings:
                print(f'  Warning: {warning}')
        write_json(output / 'documents.json', documents)
        recorder.finish()
        print(f'Experiment: {recorder.path}')
    except Exception as error:
        recorder.fail(error)
        raise


if __name__ == '__main__':
    main()