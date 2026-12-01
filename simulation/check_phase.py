"""Score encoder localization when both publication and phase are observed.
"""
from pathlib import Path
from collections import defaultdict,Counter
import argparse,csv,json
def load(p):
    with p.open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))
def run(r,out):
    pub=defaultdict(dict)
    for row in load(r/'publications.csv'):
        pub[row['history'],row['change']][int(row['publication'])]=int(row['reference_value']),int(row['target_value'])
    groups=defaultdict(list)
    for e in load(r/'events.csv'):groups[e['scenario']].append(e)
    results={}
    for case,ev in groups.items():
        pp=pub[ev[0]['history'],ev[0]['change']]
        first={f'L3:{i}' for i,(a,b) in pp.items() if a!=b}
        for row in ev:
            src,zt=row['recorded_source'],row['snapshot']
            if src=='' or zt=='':continue
            a,b=pp[int(src)];zr=int(row['reference_phase'])
            if a==b and int(zt)==zr and int(row['captured_bus'])!=(a^zr):first.add('L4:'+row['transmission'])
        results[case]=first
    counts=defaultdict(Counter);decisions=[]
    for s in load(r/'scenarios.csv'):
        case=s['scenario'];view=s['evidence']
        first=results[case];truth=set(filter(None,s['truth_first'].split(';')));baseline=set(filter(None,s['returned_first'].split(';')))
        assert first<=baseline and first<=truth
        decisions.append({'scenario':case,'evidence':view,'oracle_first':s['truth_first'],'link_only':s['returned_first'],'link_and_phase':';'.join(sorted(first))})
        if truth:
            c=counts[view];c['nonempty_truth_windows']+=1;c['exact']+=first==truth;c['at_least_one']+=bool(first)
            c['original_L4_nodes_with_insufficient_phase_evidence']+=len(baseline-first)
            c['windows_losing_a_previously_reported_point']+=bool(baseline-first)
    out.mkdir(exist_ok=True,parents=True)
    with (out/'phase_localization.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,list(decisions[0]),lineterminator='\n');w.writeheader();w.writerows(decisions)
    (out/'phase_localization.json').write_text(json.dumps(counts,sort_keys=True,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(counts,indent=2))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--results',required=True,type=Path);ap.add_argument('--out',required=True,type=Path)
    opt=ap.parse_args();run(opt.results,opt.out)
