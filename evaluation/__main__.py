"""CLI: python -m evaluation experiment1.json experiment2.json --output analysis.json"""
import argparse
import json
from pathlib import Path
from .loader import load_experiment
from .comparator import analyze,compare


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('files',nargs='+'); p.add_argument('--output',default='analysis.json'); p.add_argument('--threshold',type=int,default=40)
    args=p.parse_args()
    if args.threshold<0: p.error('threshold must be >= 0')
    reports=[analyze(r,args.threshold) for i,f in enumerate(args.files,1) for r in load_experiment(f,prefix=f'[{i}] {Path(f).name}')]
    Path(args.output).write_text(json.dumps({'reports':reports,'comparison':compare(reports)},ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    for r in reports:
        print(r['label'],r['extraction']['valid_triples'],r['coverage'].get('source_coverage'))
    print(f'Saved: {args.output}')

if __name__=='__main__': main()
