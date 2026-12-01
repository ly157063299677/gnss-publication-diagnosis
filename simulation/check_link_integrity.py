"""Estimate field verdict errors when a send is assigned the other feasible publication.
"""
import argparse
import csv
import itertools
import json
import math
import random
import statistics
from collections import Counter, defaultdict
from pathlib import Path


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def export(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer=csv.DictWriter(f, fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def reported_mismatch(field, identifier, phase, candidates):
    """Compare the capture with the field predicted by the supplied identifier."""
    return field != (candidates[identifier] ^ phase)


def stats(vals):
    return dict(min=min(vals), median=statistics.median(vals), max=max(vals),
                mean=round(statistics.mean(vals), 6))


def main(results, out):
    out.mkdir(parents=True,exist_ok=True)
    source=read(results / "events.csv")
    events=[e for e in source if e["evidence"]=="full"]
    ref={(int(p["history"]),p["change"],int(p["publication"])):int(p["reference_value"])
         for p in read(results / "publications.csv")}
    truth_by_scenario={s["scenario"]: s["truth"]=="discrepant"
                       for s in read(results / "scenarios.csv") if s["evidence"]=="full"}
    histories=defaultdict(list)
    positions=set()
    sensitive=set()
    for e in events:
        k,h=int(e["epoch"]),int(e["history"])
        phase,field=int(e["reference_phase"]),int(e["captured_bus"])
        identifier=int(e["recorded_source"])
        assert k>0 and identifier in (k-1,k)
        candidates={j:ref[h,e["change"],j] for j in (k-1,k)}
        alternate=2*k-1-identifier
        correct=reported_mismatch(field,identifier,phase,candidates)
        corrupted=reported_mismatch(field,alternate,phase,candidates)
        # Score the recorded verdict against the original source.
        assert identifier==int(e["truth_source"])
        assert correct==(e["truth"]=="discrepant")
        assert (correct != corrupted)==(candidates[k]!=candidates[k-1])
        pos=h,k
        positions.add(pos)
        if correct!=corrupted:
            sensitive.add(pos)
        histories[e["scenario"]].append((pos,field,phase,identifier,alternate,candidates,correct,corrupted))
    positions=sorted(positions)
    assert len(positions)==384 and len(histories)==512 and len(events)==1536
    assert all(len(row)==3 and len({x[0] for x in row})==3 for row in histories.values())
    rates=(0.,.01,.05,.10)
    exact_rows=[]
    totals=defaultdict(Counter)
    for sc,records in sorted(histories.items()):
        positive=truth_by_scenario[sc]
        assert positive==any(x[6] for x in records)
        for p in rates:
            # Conditional probability of NO discrepant send if the window is tested
            # on the observed complete fields, with each visible ID flipped independently.
            p_no=math.prod((1-p)*(not x[6])+p*(not x[7]) for x in records)
            err=p_no if positive else 1-p_no
            # Independent check: enumerate all eight ID substitutions, issue all
            # three field decisions using supplied IDs, then score the window.
            direct=0.
            for mask in itertools.product((False,True),repeat=3):
                judged=any(reported_mismatch(x[1],x[4] if m else x[3],x[2],x[5])
                           for x,m in zip(records,mask))
                if judged!=positive:
                    direct+=p**sum(mask)*(1-p)**(3-sum(mask))
            assert abs(direct-err)<2e-14
            totals[p]["fn" if positive else "fp"]+=err
            exact_rows.append(dict(scenario=sc,input_history=records[0][0][0],
                replacement_probability=p,window_truth="discrepant" if positive else "consistent",
                candidate_sensitive_sends=sum(x[6]!=x[7] for x in records),
                exact_window_error_probability=round(err,12)))
    draws=[]
    for draw in range(64):
        # The same uniforms are thresholded at every rate, and the same changed
        # positions apply to all four variants of a history.
        seed=88421+1009*draw
        rng=random.Random(seed)
        u={pos:rng.random() for pos in positions}
        for p in rates:
            flipped={pos for pos in positions if u[pos]<p}
            fp=fn=bad_calls=0
            for sc,records in sorted(histories.items()):
                decisions=[reported_mismatch(x[1],x[4] if x[0] in flipped else x[3],x[2],x[5])
                           for x in records]
                truth=truth_by_scenario[sc]
                fp+=int(not truth and any(decisions))
                fn+=int(truth and not any(decisions))
                bad_calls+=sum(v!=x[6] for x,v in zip(records,decisions))
            assert bad_calls==4*len(flipped & sensitive)
            draws.append(dict(draw=draw,seed=seed,replacement_probability=p,
                flipped_positions=len(flipped),changed_field_verdicts=bad_calls,
                false_positive_windows=fp,false_negative_windows=fn))
    summary={"scope":"Fixed complete mixed-schedule histories; wrong-ID stress, no missing IDs or phases.",
             "tested_rule":"Strict M1, trusting the presented identifier; field-level decisions only.",
             "draws":64,"window_positive":sum(truth_by_scenario.values()),
             "window_consistent":len(histories)-sum(truth_by_scenario.values()),
             "distinct_send_positions":len(positions),"sensitive_positions":len(sensitive),"rates":{}}
    for p in rates:
        selected=[x for x in draws if x["replacement_probability"]==p]
        fp,fn=totals[p]["fp"],totals[p]["fn"]
        summary["rates"][str(p)]={
          "exact_expected_false_positive_windows":round(fp,6),
          "exact_false_positive_rate_percent":round(100*fp/summary["window_consistent"],6),
          "exact_expected_false_negative_windows":round(fn,6),
          "exact_false_negative_rate_percent":round(100*fn/summary["window_positive"],6),
          "drawn_false_positive_windows":stats([x["false_positive_windows"] for x in selected]),
          "drawn_false_negative_windows":stats([x["false_negative_windows"] for x in selected])}
    export(out/"by_draw.csv",draws)
    export(out/"conditional_window_risk.csv",exact_rows)
    (out/"summary.json").write_bytes((json.dumps(summary,indent=2,sort_keys=True)+"\n").encode("utf-8"))
    print(json.dumps(summary,indent=2))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results",type=Path,default=Path("results"))
    parser.add_argument("--out",type=Path,default=Path("link_integrity"))
    args=parser.parse_args(); main(args.results,args.out)
