"""Check the saved study files without invoking the generation or diagnosis routines."""
import argparse, csv, json
from collections import defaultdict
from pathlib import Path

ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=Path('results'))
root=ap.parse_args().out
def rows(name):
    with (root/(name+'.csv')).open(encoding='utf-8',newline='') as stream:
        return list(csv.DictReader(stream))
def joined(statuses):
    return 'discrepant' if 'discrepant' in statuses else ('inconclusive' if 'inconclusive' in statuses else 'consistent')
def status(x,y): return 'discrepant' if x!=y else 'consistent'
pubs=rows('publications')
pub={(r['history'],r['change'],int(r['publication'])):r for r in pubs}
scenarios=rows('scenarios'); events=rows('events')
assert len(scenarios)==1024 and len(events)==3072 and len(pubs)==2048 and len(rows('input_histories'))==4096
group=defaultdict(list)
for e in events:
    key=e['history'],e['change']
    r=pub[key+(int(e['truth_source']),)]
    p=pub[key+(int(e['epoch']),)]
    phase=int(e['reference_phase']); field=int(e['captured_bus'])
    # Addition modulo two is used instead of the implementation's XOR expression.
    actual_gold=(int(r['oracle_nominal_value'])+phase)%2
    fixed_expected=(int(p['reference_value'])+phase)%2
    assert e['truth']==status(actual_gold,field)
    assert e['M0']==status(fixed_expected,field)
    assert e['M1']==('inconclusive' if not e['recorded_source'] else status(actual_gold,field))
    if e['local_replay_output']:
        decoded=(int(r['target_value'])+int(e['snapshot']))%2
        assert int(e['local_replay_output'])==decoded
        assert e['replay_decision']==('matches_target' if decoded==field else 'persists')
    group[e['scenario']].append(e)
for s in scenarios:
    e=group[s['scenario']];assert len(e)==3
    for k in ('M0','M1','truth'):
        assert s[k]==joined([v[k] for v in e])
    key=s['history'],s['change']
    pp=[pub[key+(j,)] for j in range(int(s['onset'])-1,int(s['onset'])+3)]
    internal={f"L3:{r['publication']}" for r in pp if r['target_value']!=r['oracle_nominal_value']}
    extra={f"L4:{v['epoch']}" for v in e if v['truth']=='discrepant' and
           v['target_pub_for_truth_source']==v['reference_pub_for_truth_source']}
    assert s['truth_first']==';'.join(sorted(internal|extra))
with (root/'metrics.json').open(encoding='utf-8') as stream: metrics=json.load(stream)
for view,m in metrics.items():
    pool=[s for s in scenarios if s['evidence']==view]
    for method in ('M0','M1','M2','M3'):
        for ground,counts in m['boundary'][method].items():
            part=[s for s in pool if s['truth']==ground]
            assert len(part)==counts['n']
            for val in ('discrepant','consistent','inconclusive'):assert counts[val]==sum(s[method]==val for s in part)
    assert all(s['M1']==s['M2']==s['M3'] for s in pool)
print('OK: saved input, publication, event, scenario and metric tables agree.')
sensitivity=rows('schedule_sensitivity')
assert len(sensitivity)==1024
for row in sensitivity:
    if row['schedule']=='current_only':
        pair=[pub[(row['history'],row['change'],i)] for i in
              range(int(row['onset']),int(row['onset'])+3)]
        # With aligned schedules the common phase cancels in the comparison.
        # The complement can affect the onset publication only.
        expected=joined([status(int(p['target_value']) ^
                        int(i==0 and row['change'] in ('S4','S5')),
                        int(p['oracle_nominal_value'])) for i,p in enumerate(pair)])
        assert row['truth']==row['M0']==row['M1']==expected
with (root/'schedule_sensitivity.json').open(encoding='utf-8') as stream:sched=json.load(stream)
for name,data in sched.items():
    for gt,counts in data.items():
        sub=[s for s in sensitivity if s['schedule']==name and s['truth']==gt]
        assert counts==dict(n=len(sub),M0=sum(s['M0']=='discrepant' for s in sub),
                            M1=sum(s['M1']=='discrepant' for s in sub))
print('OK: fixed-schedule sensitivity reproduces its own ground-truth labels and denominators.')
