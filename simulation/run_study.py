"""Finite, synthetic trace study; Python 3.9+, no third-party packages."""
import argparse
import csv
import hashlib
import json
import random
import math
from collections import Counter, defaultdict
from pathlib import Path

SEED = 731291
HISTORIES = 128
EPOCHS = 32
WINDOW = 3
VARIANTS = ("S1", "S3", "S4", "S5")
VIEWS = ("full", "loss")
D, C, U = "discrepant", "consistent", "inconclusive"

def dump(path, item):
    path.write_text(json.dumps(item, indent=2, sort_keys=True) + "\n", encoding="utf-8")

def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as io:
        w = csv.DictWriter(io, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

def make_history(seed):
    rng = random.Random(seed)
    prior = rng.randint(-8, 8)
    init = rng.randrange(2)
    margin, toggle, source, keep_id, keep_phase = [], [], [], [], []
    for k in range(EPOCHS):
        prior = (3 * prior) // 4 + rng.randint(-9, 9)
        margin.append(prior)
        toggle.append(int(rng.random() < .20))
        source.append(k-1 if k and rng.random() < .30 else k)
        keep_id.append(rng.random() >= .35)
        keep_phase.append(rng.random() >= .40)
    return margin, init, toggle, source, keep_id, keep_phase

def execute_l2_l3(margins):
    # Nominal latch, initially zero. No comparison outside the modeled output bit.
    last, run, valid = None, 0, 0
    out = []
    for m in margins:
        decision = int(m >= 0)
        run = run+1 if decision == last else 1
        if run >= 2: valid = decision
        out.append(valid)
        last = decision
    return out

def independent_spec(margins, initial_phase, commands):
    # Derived directly from the definition: most recent pair of equal signs.
    # Reconstruct phase by parity of the command prefix, not the executable accumulator.
    signs = [int(v >= 0) for v in margins]
    nominal = []
    for end in range(len(signs)):
        hits = [i for i in range(1,end+1) if signs[i-1] == signs[i]]
        nominal.append(signs[hits[-1]] if hits else 0)
    phases = [(initial_phase + sum(commands[:k+1])) % 2 for k in range(len(commands))]
    return nominal, phases

def phase_trace(initial, commands):
    out = []
    for c in commands:
        if c: initial = 1-initial
        out.append(initial)
    return out

def execute_target(nominal, phase, source, onset, variant):
    pubs = nominal.copy()
    if variant in ("S3", "S5"): pubs[onset] = nominal[onset-1]
    # Stateful receiver latch is unchanged by a one-epoch publication-register mutation.
    bus = [pubs[p] ^ phase[k] ^ int(variant in ("S4","S5") and p==onset)
           for k,p in enumerate(source)]
    return pubs, bus

def combine(values):
    return D if D in values else (U if U in values else C)

def label(a,b): return D if a != b else C
def node(layer,k): return f"{layer}:{k}"

def methods(window, nominal, ref_phase, target_pub, trace, relevant_pubs):
    # No injection specification, unmasked provenance, truth, or expected outcomes
    # enter this function. Target snapshots can be unavailable irrespective of source ID.
    m0=[];m1=[]; first=set(); replay=[]
    for p in relevant_pubs:
        if nominal[p] != target_pub[p]: first.add(node("L3",p))
    for k in window:
        source,field,snapshot=trace[k]
        m0.append(label(field, nominal[k] ^ ref_phase[k]))
        if source is None:
            m1.append(U); replay.append("no_link"); continue
        decision=label(field,nominal[source] ^ ref_phase[k]);m1.append(decision)
        if decision==C: replay.append("no_mismatch"); continue
        if nominal[source]==target_pub[source]: first.add(node("L4",k))
        if snapshot is None: replay.append("no_snapshot"); continue
        local=target_pub[source] ^ snapshot
        replay.append("matches_target" if field==local else "persists")
    return combine(m0),combine(m1),first,replay,m0,m1

def setstr(s): return ";".join(sorted(s))

def run(current_only=False):
    scenarios=[]; events=[]; inputs=[]; publications=[]
    for h in range(HISTORIES):
        seed=SEED+1009*h
        margin,init,cmd,source,idvis,pvis=make_history(seed)
        if current_only: source=list(range(EPOCHS))
        nom=execute_l2_l3(margin);phase=phase_trace(init,cmd)
        gold_state,gold_phase=independent_spec(margin,init,cmd)
        assert nom==gold_state and phase==gold_phase
        pool=list(range(6,EPOCHS-WINDOW+1))
        switches=[j for j in pool if gold_state[j]!=gold_state[j-1]]
        # Fixed design: enrich half of histories for informative single-change controls.
        onset=random.Random(seed+89101).choice(switches if h%2==0 and switches else pool)
        window=list(range(onset,onset+WINDOW))
        # Current and immediately preceding publications can supply a transmission.
        # All four nominal/target publication pairs in the buffer are observed during localization.
        relevant=list(range(onset-1,onset+WINDOW))
        for k in range(EPOCHS):
            inputs.append(dict(history=h,seed=seed,epoch=k,margin=margin[k],initial_phase=init,
                     toggle=cmd[k],target_source=source[k],keep_link=int(idvis[k]),
                     keep_snapshot=int(pvis[k]),nominal_published=nom[k],nominal_phase=phase[k],onset=onset))
        for v in VARIANTS:
            tp,bus=execute_target(nom,phase,source,onset,v)
            for p in relevant:
                publications.append(dict(history=h,change=v,onset=onset,publication=p,
                 reference_value=nom[p],target_value=tp[p],oracle_nominal_value=gold_state[p]))
            # Adjudication uses full, pristine capture metadata, not the method decision.
            # Expected bus maps declared nominal bit and independent oracle phase by equality.
            tstatus=[label(bus[k],int(gold_state[source[k]]!=gold_phase[k])) for k in window]
            truth=combine(tstatus)
            true_first={node("L3",p) for p in relevant if tp[p]!=gold_state[p]}
            for k,verdict in zip(window,tstatus):
                # L4 is first on its dependency branch iff its actual source publication agrees.
                if verdict==D and tp[source[k]]==gold_state[source[k]]:
                    true_first.add(node("L4",k))
            internal=bool(any(tp[p]!=gold_state[p] for p in relevant))
            changed_pub_sent=onset in [source[k] for k in window]
            cancel_count=sum(tp[source[k]]!=gold_state[source[k]] and verd==C for k,verd in zip(window,tstatus))
            for view in VIEWS:
                taken={k:(source[k] if view=="full" or idvis[k] else None, bus[k],
                          phase[k] if view=="full" or pvis[k] else None) for k in window}
                m0,m1,found,rep,ev0,ev1=methods(window,nom,phase,tp,taken,relevant)
                assert found <= true_first
                sc=f"H{h:03d}-{v}-{view}"
                core=dict(scenario=sc,history=h,seed=seed,change=v,evidence=view,onset=onset)
                scenarios.append(dict(**core,truth=truth,M0=m0,M1=m1,M2=m1,M3=m1,
                  changed_pub_sent=int(changed_pub_sent),l3_discrepant=int(internal),
                  canceled_transmissions=cancel_count,truth_first=setstr(true_first),returned_first=setstr(found),
                  complete_links=int(all(taken[k][0] is not None for k in window))))
                for j,k in enumerate(window):
                    p=source[k]; registered,field,snap=taken[k]
                    isolated=int(tp[p]!=gold_phase[k])
                    replay_truth=("not_applicable" if tstatus[j]==C else
                         "matches_target" if isolated==field else "persists")
                    if rep[j] in ("matches_target","persists"):
                        assert rep[j]==replay_truth
                    events.append(dict(**core,epoch=k,transmission=k,truth_source=p,
                      recorded_source=registered,snapshot=snap,reference_phase=phase[k],
                      target_pub_for_truth_source=tp[p],reference_pub_for_truth_source=gold_state[p],
                      reference_bus_at_truth_source=int(gold_state[p]!=gold_phase[k]),
                      captured_bus=field,M0=ev0[j],M1=ev1[j],truth=tstatus[j],
                      replay_truth=replay_truth,replay_decision=rep[j],
                      local_replay_output=tp[p]^snap if rep[j] in ("matches_target","persists") else None))
    return inputs,scenarios,events,publications

def summary(scenarios,events):
    metric={}
    for view in VIEWS:
        sr=[s for s in scenarios if s['evidence']==view]
        ev=[e for e in events if e['evidence']==view]
        boundary={}
        for method in ("M0","M1","M2","M3"):
            boundary[method]={}
            for gt in (D,C):
                decisions=[r[method] for r in sr if r['truth']==gt]
                boundary[method][gt]={x:decisions.count(x) for x in (D,C,U)}
                boundary[method][gt]['n']=len(decisions)
        eligible=[s for s in sr if s['truth_first']]
        full=[s for s in eligible if s['complete_links']]
        pos_events=[e for e in ev if e['truth']==D]
        replay_break=Counter(e['replay_decision'] for e in pos_events)
        independently_eligible=[e for e in pos_events if e['recorded_source'] is not None and e['snapshot'] is not None]
        metric[view]=dict(boundary=boundary, localization=dict(all_truth_nonempty=len(eligible),
            fully_observed=len(full),exact_fully_observed=sum(s['returned_first']==s['truth_first'] for s in full),
            exact_among_all=sum(s['returned_first']==s['truth_first'] for s in eligible),
            nonempty_among_all=sum(bool(s['returned_first']) for s in eligible)),
            replay=dict(truth_discrepant_transmissions=len(pos_events),eligible=len(independently_eligible),
            outcomes=dict(replay_break),correct_on_eligible=sum(e['replay_truth']==e['replay_decision'] for e in independently_eligible)),
            cases_by_variant={v:{'total':sum(s['change']==v for s in sr),
            'output_discrepant':sum(s['change']==v and s['truth']==D for s in sr),
            'l3_changed':sum(s['change']==v and s['l3_discrepant'] for s in sr),
            'changed_pub_seen':sum(s['change']==v and s['changed_pub_sent'] for s in sr),
            'internal_discrepant_external_consistent':sum(s['change']==v and s['l3_discrepant'] and s['truth']==C for s in sr),
            'field_cancelled_and_visible':sum(s['change']==v and s['canceled_transmissions']>0 for s in sr)
            } for v in VARIANTS})
    return metric

def bootstrap(scenarios):
    # Paired history-cluster resampling, separately in the two trigger-selection strata.
    # Only two prespecified nonzero contrasts are summarized. No binomial claim for
    # deterministic all-success or zero-error cases.
    cluster=[[0,0,0,0] for _ in range(HISTORIES)]
    for s in scenarios:
        x=cluster[s['history']]
        if s['evidence']=='full' and s['truth']==C:
            x[0]+=int(s['M0']==D)-int(s['M1']==D)
            x[1]+=1
        if s['truth']==D:
            if s['evidence']=='full':
                x[2]+=int(s['M1']==D)
                x[3]+=1
            else:
                x[2]-=int(s['M1']==D)
    B=4000; rs=300419; g=random.Random(rs); samples=[[],[]]
    for _ in range(B):
        idx=[2*g.randrange(HISTORIES//2)+s for s in (0,1) for j in range(HISTORIES//2)]
        totals=[sum(cluster[h][i] for h in idx) for i in range(4)]
        for j in (0,1):
            samples[j].append(100*totals[j*2]/totals[j*2+1])
    def q(vals,p):
        vals=sorted(vals); a=p*(len(vals)-1); i=math.floor(a)
        return vals[i]+(vals[min(i+1,len(vals)-1)]-vals[i])*(a-i)
    totals=[sum(row[j] for row in cluster) for j in range(4)]
    return dict(replicates=B,seed=rs,unit='input history',strata='trigger scheduling, history ID parity',
        interval='95% percentile; linear interpolation; percentage points',
        contrasts={name:dict(estimate=100*totals[2*j]/totals[2*j+1],
          low=q(samples[j],.025), high=q(samples[j],.975))
          for j,name in enumerate(('false_positive_M0_minus_M1_full','detection_M1_full_minus_loss'))})

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=Path('results'));out=ap.parse_args().out
    out.mkdir(parents=True,exist_ok=True)
    inputs,scenarios,events,publications=run()
    write_csv(out/'input_histories.csv',inputs);write_csv(out/'scenarios.csv',scenarios);write_csv(out/'events.csv',events)
    write_csv(out/'publications.csv',publications)
    dump(out/'metrics.json',summary(scenarios,events))
    dump(out/'paired_intervals.json',bootstrap(scenarios))
    # Controlled sensitivity, on the SAME stimuli and selected trigger. Schedule is
    # overridden only after all random draws; scoring truth must be recomputed.
    _,current,_,_=run(current_only=True)
    keys=('history','change','onset','truth','M0','M1')
    sr=[dict(schedule=n,**{k:s[k] for k in keys}) for n,rs in
       (('mixed',scenarios),('current_only',current)) for s in rs if s['evidence']=='full']
    write_csv(out/'schedule_sensitivity.csv',sr)
    sched={}
    for schedule in ('mixed','current_only'):
        subset=[p for p in sr if p['schedule']==schedule]
        sched[schedule]={g:dict(n=sum(p['truth']==g for p in subset),
           **{m:sum(p['truth']==g and p[m]==D for p in subset) for m in ('M0','M1')})
           for g in (D,C)}
    dump(out/'schedule_sensitivity.json',sched)
    dump(out/'manifest.json',dict(master_seed=SEED,seed_stride=1009,histories=HISTORIES,
         epochs=EPOCHS,window=WINDOW,variants=VARIANTS,evidence=VIEWS,stdlib_only=True,
         history_rows=len(inputs),scenario_rows=len(scenarios),event_rows=len(events),publication_rows=len(publications),
         scheduling={'previous_publication_probability':.30,'toggle_probability':.20},
         loss={'source_reference_probability':.35,'state_snapshot_probability':.40},
         script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()))
    print(f'{len(inputs)} history epochs; {len(scenarios)} scenario windows; {len(events)} evaluated transmissions.')

if __name__=='__main__': main()
