"""Describe, by onset-selection stratum, the original mixed/full positional false positives."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

def run(results,out):
    c=defaultdict(Counter); groups=defaultdict(set)
    with (results/'scenarios.csv').open(encoding='utf-8',newline='') as f:
        for r in csv.DictReader(f):
            if r['evidence']!='full': continue
            h=int(r['history']);s='uniform_onset' if h%2 else 'transition_enriched'
            groups[s].add(h); c[s]['windows']+=1
            if r['truth']!='consistent': continue
            c[s]['verified_consistent_windows']+=1
            c[s]['positional_false_positives']+=r['M0']=='discrepant'
    output={k:dict(histories=len(groups[k]),**c[k]) for k in sorted(c)}
    out.mkdir(parents=True,exist_ok=True)
    (out/'summary.json').write_bytes((json.dumps(output,indent=2,sort_keys=True)+'\n').encode())
    print(json.dumps(output))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--results',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();run(a.results,a.out)
