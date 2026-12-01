"""Conditional repeatability under 64 independent pseudorandom mask draws."""
import argparse,csv,json,random
from pathlib import Path
from collections import defaultdict

D,C,U='discrepant','consistent','inconclusive'
SEEDS=[19074011+7919*j for j in range(64)]
def load(path):
    with path.open(encoding='utf-8',newline='') as f: return list(csv.DictReader(f))
def quantile(seq,q):
    s=sorted(seq); a=q*(len(s)-1); i=int(a); j=min(i+1,len(s)-1)
    return s[i]+(a-i)*(s[j]-s[i])
def score(pub,phase,field,snapshot):
    if pub is None: return U,False
    verdict=C if (pub^phase)==field else D
    return verdict,verdict==D and snapshot is not None

def run(results,out):
    histories=load(results/'input_histories.csv');groups=defaultdict(list)
    vals={(int(r['history']),int(r['epoch'])):int(r['nominal_published']) for r in histories}
    keys=sorted(vals)
    for e in load(results/'events.csv'):
        if e['evidence']=='full': groups[e['scenario']].append(e)
    rows=[]
    for replica,seed in enumerate(SEEDS):
        rng=random.Random(seed); mask={key:(rng.random()>=.35,rng.random()>=.40) for key in keys}
        det=unc=replay=positives=negatives=discrepant_events=0
        for batch in groups.values():
            visible=[]; gold=[]; checks=[]
            for e in batch:
                h,k=int(e['history']),int(e['epoch']); link,phase=mask[h,k]
                # Apply the availability mask before classifying each send.
                pub=vals[h,int(e['recorded_source'])] if link else None
                snapshot=int(e['snapshot']) if phase else None
                pred,eligible=score(pub,int(e['reference_phase']),int(e['captured_bus']),snapshot)
                visible.append(pred);replay+=int(eligible)
                true=e['truth'];gold.append(true);discrepant_events+=true==D
                assert pred==U or pred==true
                assert eligible==(true==D and link and phase)
                checks.append((link,true))
            original=D if D in gold else C
            decision=D if D in visible else U if U in visible else C
            assert (decision==D)==any(keep and v==D for keep,v in checks)
            if original==D: positives+=1;det+=int(decision==D)
            else: negatives+=1;unc+=int(decision==U)
        assert (positives,negatives,discrepant_events)==(208,304,268)
        rows.append({'replicate':replica,'mask_seed':seed,'detected_positive_windows':det,'inconclusive_consistent_windows':unc,'replay_eligible_discrepant_transmissions':replay})
    summary={'n_mask_draws':len(rows),'grouping':'one mask per history/epoch shared across all four variants; source ID and snapshot drawn independently','draws_per_history':32,'p_missing_link':.35,'p_missing_phase':.40,'quantiles':'linear interpolation at q*(n-1); descriptive across mask draws conditional on fixed inputs, variants, source schedule, window and reference/target outputs, not a confidence interval', 'metrics':{}}
    for field,n in [('detected_positive_windows',208),('inconclusive_consistent_windows',304),('replay_eligible_discrepant_transmissions',268)]:
        x=[r[field] for r in rows]; summary['metrics'][field]={'denominator':n,'min':min(x),'p02_5':quantile(x,.025),'median':quantile(x,.50),'p97_5':quantile(x,.975),'max':max(x)}
    out.mkdir(exist_ok=True,parents=True)
    with (out/'by_draw.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    (out/'summary.json').write_bytes((json.dumps(summary,indent=2,sort_keys=True)+'\n').encode('utf-8'))
    print(json.dumps(summary['metrics'],sort_keys=True))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--results',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();run(a.results,a.out)
