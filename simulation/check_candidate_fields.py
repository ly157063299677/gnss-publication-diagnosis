"""Compare a captured field with the publications allowed by the send schedule."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import product
from pathlib import Path

D, C, U = 'discrepant', 'consistent', 'inconclusive'
VIEWS = ('full', 'loss')
POLICIES = ('strict_link', 'candidate_field', 'fixed_current', 'fixed_previous')


@dataclass(frozen=True)
class Available:
    current: int
    previous: int
    phase: int
    observed: int
    link_is_current: object  # True, False, or None


def classify(r):
    """Return a field verdict from the candidates visible at this send."""
    current = D if (r.current ^ r.phase) != r.observed else C
    previous = D if (r.previous ^ r.phase) != r.observed else C
    strict = U if r.link_is_current is None else current if r.link_is_current else previous
    if strict != U:
        candidate = strict
    else:
        candidate = current if current == previous else U
    return dict(strict_link=strict, candidate_field=candidate,
                fixed_current=current, fixed_previous=previous)


def reduce_events(vals):
    return D if D in vals else U if U in vals else C


def read(path):
    with path.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with path.open('w', encoding='utf-8', newline='') as f:
        w=csv.DictWriter(f, list(rows[0]), lineterminator='\n'); w.writeheader();w.writerows(rows)


def run(results, out):
    refs={(r['history'], int(r['epoch'])):int(r['nominal_published'])
          for r in read(results/'input_histories.csv')}
    ev=read(results/'events.csv')
    grp=defaultdict(list)
    windows=[]; events=[]; unlinked=Counter(); positions=set(); transitions=Counter()
    window_count=Counter()
    for e in ev:
        h,k=e['history'],int(e['epoch']); link=e['recorded_source']
        # Both candidate publications exist at every scored epoch.
        assert k>0 and (not link or int(link) in (k-1,k))
        r=Available(refs[h,k],refs[h,k-1],int(e['reference_phase']),int(e['captured_bus']),
                    None if not link else int(link)==k)
        decisions=classify(r)
        # Use the unmasked source to score the verdict.
        truth_ref=refs[h,int(e['truth_source'])]
        truth=D if (truth_ref!=r.phase)!=bool(r.observed) else C
        assert truth==e['truth'] and decisions['strict_link']==e['M1'] and decisions['fixed_current']==e['M0']
        assert decisions['candidate_field'] in (U,truth)
        assert decisions['strict_link']==U or decisions['strict_link']==decisions['candidate_field']
        feasible = (r.current,r.previous) if r.link_is_current is None else (r.current if r.link_is_current else r.previous,)
        grp[e['scenario']].append((e,r,decisions,truth,feasible))
        if r.link_is_current is None:
            assert e['evidence']=='loss'; positions.add((h,k)); unlinked[decisions['candidate_field']]+=1
        events.append(dict(scenario=e['scenario'], history=h, evidence=e['evidence'], epoch=k,
                           recorded_source=link, reference_current=r.current, reference_previous=r.previous,
                           reference_phase=r.phase, captured_field=r.observed, **decisions, verified_status=truth))
    gold={r['scenario']:r for r in read(results/'scenarios.csv')}
    for scenario,batch in grp.items():
        view=batch[0][0]['evidence'];h=batch[0][0]['history']; change=batch[0][0]['change']; assert len(batch)==3
        truth=reduce_events([b[3] for b in batch]); assert gold[scenario]['truth']==truth
        decisions={key:reduce_events([b[2][key] for b in batch]) for key in POLICIES}
        assert decisions['strict_link']==gold[scenario]['M1'] and decisions['fixed_current']==gold[scenario]['M0']
        # An independent exhaustive checker considers the Cartesian product of all allowed
        # source choices at the three sends.
        possibilities=set()
        for assignment in product(*(b[4] for b in batch)):
            matches=[bool(p)!=bool(b[1].phase) for p,b in zip(assignment,batch)]
            possibilities.add(C if all(m==bool(b[1].observed) for m,b in zip(matches,batch)) else D)
        assert decisions['candidate_field']==(next(iter(possibilities)) if len(possibilities)==1 else U)
        assert decisions['candidate_field'] in (U,truth)
        for key,val in decisions.items(): window_count[view,key,truth,val]+=1
        transitions[view,decisions['strict_link'],decisions['candidate_field']]+=1
        windows.append(dict(scenario=scenario,history=h,evidence=view,variant=change,**decisions,verified_status=truth))
    su={'estimand':'field-value disagreement only; never infers a hidden source, localizes a field or triggers replay',
        'window_counts':{v:{k:{t:{x:window_count[v,k,t,x] for x in (D,C,U)} for t in (D,C)} for k in POLICIES} for v in VIEWS},
        'masked_strict_to_candidate':{s:{c:transitions['loss',s,c] for c in (D,C,U)} for s in (D,C,U)},
        'missing_source_event_rows':dict(sorted(unlinked.items())), 'distinct_missing_history_epoch_pairs':len(positions)}
    out.mkdir(parents=True,exist_ok=True)
    write(out/'events.csv',events);write(out/'windows.csv',windows)
    (out/'summary.json').write_bytes((json.dumps(su,indent=2,sort_keys=True)+'\n').encode())
    print(f'Checked {len(windows)} window views and {len(events)} transmission views.')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--results',type=Path,default=Path('results'));p.add_argument('--out',type=Path,default=Path('candidate_rerun'))
    a=p.parse_args();run(a.results,a.out)
