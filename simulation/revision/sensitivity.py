"""Sensitivity analyses for the publication/encoding model (Python 3.9+, standard library).

From the repository root: python simulation/revision/sensitivity.py
Optional: add --original PATH/TO/simulation/results to compare the baseline
with the original 4,096 epoch rows and all 3,072 scored transmission views.

The baseline reproduces the random draw order in run_study.py. Each row
changes one setting while preserving the history, onset and random uniforms.
A buffer permits reads of retained versions in any order. The depth is the
number of eligible versions including the current one, not a FIFO length.
In the "support_only" rows the actual reads stay fixed at depth 2 but
diagnosis allows extra earlier sources when the recorded link is hidden.
"send_gate" independently gates the output after encoding. Only transmitted
fields are scored in these two rows, so window metrics are left empty.
All counts pool four conditions over the same 128 histories. The numerators
for false positives and detections use the consistent and discrepant counts
at the indicated unit. Inconclusive counts include both oracle classes.

Column key
----------
older, toggle, hide_link, hide_phase and send_gate are probabilities.
depth is the number of source versions in the generator and support the
number considered when a link is missing. The older=0 sweep retains the
two-version diagnostic policy. The depth=1 control also restricts the
diagnostic policy to the current version. A recorded identifier, when
visible, always takes precedence except in the epoch comparator.
older_reads, hidden_links and hidden_phases count transmitted fields across
variants. eligible counts replayable discrepant fields and reproduced the
subset whose replay equals the observed field. affected counts windows
with any oracle first divergence. exact_assumed and exact_recorded count
exact sets under common phase and documented phase agreement, respectively.
send_ and window_ identify the observation unit; D and C give truth totals.
epoch is M0, strict is masked M1, candidates uses unanimous field verdicts,
and last_lag fills a missing link using the last observed lag in that window,
defaulting to zero. tp/fp count discrepancy calls; U_D/U_C are abstentions
among oracle discrepancies/agreements. No candidate or lag imputation
enters localization or replay.
"""

import argparse
import csv
import random
from collections import Counter
from dataclasses import dataclass, replace
from itertools import product
from pathlib import Path

from revision_io import check_output

D, C, U = "discrepant", "consistent", "inconclusive"
VARIANTS = ("S1", "S3", "S4", "S5")
METHODS = ("epoch", "strict", "candidates", "last_lag")


@dataclass(frozen=True)
class Setting:
    factor: str = "baseline"
    older: float = .30
    toggle: float = .20
    hide_link: float = .35
    hide_phase: float = .40
    depth: int = 2
    support: int = 2
    send_gate: float = 1.0


def settings():
    base = Setting()
    yield base
    for key, values in (
        ("older", [0, .10, .50, .75]),
        ("toggle", [0, .50, 1]),
        ("hide_link", [0, .70, 1]),
        ("hide_phase", [0, .80, 1]),
        ("send_gate", [.50, .75]),
    ):
        for value in values:
            yield replace(base, factor=key, **{key: value})
    yield replace(base, factor="depth", older=0, depth=1, support=1)
    for depth in (3, 4):
        yield replace(base, factor="depth", depth=depth, support=depth)
        yield replace(base, factor="support_only", support=depth)


def history(h, cfg):
    seed = 731291 + 1009 * h
    rng = random.Random(seed)
    # A separate stream leaves the original random sequence intact.
    gate_rng = random.Random(seed + 20260217)
    value = rng.randint(-8, 8)
    initial = rng.randrange(2)
    margins, toggles, phases, slots, links, snapshots, gates = [], [], [], [], [], [], []
    phase = initial
    nominal = []
    state = 0
    for k in range(32):
        value = (3 * value) // 4 + rng.randint(-9, 9)
        if k and (margins[-1] >= 0) == (value >= 0):
            state = int(value >= 0)
        margins.append(value)
        nominal.append(state)
        toggle = int(rng.random() < cfg.toggle)
        toggles.append(toggle)
        phase ^= toggle
        phases.append(phase)
        # Conditional on an older read, u / older is uniform on [0,1).
        u = rng.random() if k else 1.0
        if u < cfg.older:
            lag = 1 + int((u / cfg.older) * min(k, cfg.depth - 1))
        else:
            lag = 0
        slots.append(k - lag)
        links.append(rng.random() >= cfg.hide_link)
        snapshots.append(rng.random() >= cfg.hide_phase)
        gates.append(gate_rng.random() < cfg.send_gate)
    pool = list(range(6, 30))
    transitions = [k for k in pool if nominal[k] != nominal[k-1]]
    choices = transitions if h % 2 == 0 and transitions else pool
    start = random.Random(seed + 89101).choice(choices)
    # The independent oracle uses the most recent equal-sign pair and parity.
    oracle = []
    for k in range(32):
        latest = next((j for j in range(k, 0, -1)
                       if (margins[j] >= 0) == (margins[j-1] >= 0)), None)
        oracle.append(int(margins[latest] >= 0) if latest else 0)
    oracle_phase = [(initial + sum(toggles[:k+1])) % 2 for k in range(32)]
    assert nominal == oracle and phases == oracle_phase
    inputs = [(h, seed, k, margins[k], initial, toggles[k], slots[k], int(links[k]),
               int(snapshots[k]), nominal[k], phases[k], start) for k in range(32)]
    return start, nominal, phases, oracle, oracle_phase, slots, links, snapshots, gates, inputs


def combine(values):
    if D in values:
        return D
    return U if U in values else C


def judge(k, link, field, phase, nominal, support, previous_lag):
    """Only recorded evidence enters these four rules."""
    def compare(j):
        return D if (nominal[j] ^ phase) != field else C

    if link is None:
        allowed = range(k - support + 1, k + 1)
        possible = {compare(j) for j in allowed}
        candidate = next(iter(possible)) if len(possible) == 1 else U
        strict = U
    else:
        allowed = (link,)
        strict = candidate = compare(link)
        previous_lag = k - link
    results = dict(epoch=compare(k), strict=strict, candidates=candidate,
                   last_lag=compare(k - previous_lag))
    return results, previous_lag, [nominal[j] ^ phase for j in allowed]


def tally(counts, unit, truth, verdicts):
    counts[unit, truth] += 1
    for method, verdict in verdicts.items():
        counts[unit, method, truth, verdict] += 1
    assert verdicts["strict"] in (U, truth)
    assert verdicts["candidates"] in (U, truth)


def evaluate(cfg, original=None):
    counts = Counter()
    original_inputs, original_events = [], {}
    for h in range(128):
        (start, nominal, phase, oracle, gold_phase, slots, links, snapshots,
         gates, inputs) = history(h, cfg)
        original_inputs.extend(inputs)
        window = range(start, start + 3)
        for variant in VARIANTS:
            target = nominal.copy()
            if variant in ("S3", "S5"):
                target[start] = nominal[start-1]
            first = {("L3", start)} if target[start] != nominal[start] else set()
            assumed, verified = first.copy(), first.copy()
            lag = 0
            truths, observations, all_fields = [], [], []
            by_method = {method: [] for method in METHODS}
            for k in window:
                src = slots[k]
                channel_flip = int(variant in ("S4", "S5") and src == start)
                field = target[src] ^ phase[k] ^ channel_flip
                if not gates[k]:
                    continue
                truth = D if field != int(oracle[src] != gold_phase[k]) else C
                link = src if links[k] else None
                verdicts, lag, fields = judge(k, link, field, phase[k], nominal, cfg.support, lag)
                tally(counts, "send", truth, verdicts)
                truths.append(truth)
                observations.append(field)
                all_fields.append(fields)
                for method, verdict in verdicts.items():
                    by_method[method].append(verdict)
                counts["older_reads"] += int(src != k)
                counts["hidden_links"] += int(link is None)
                counts["hidden_phases"] += int(not snapshots[k])
                if truth == D and target[src] == oracle[src]:
                    first.add(("L4", k))
                if verdicts["strict"] == D:
                    if target[link] == nominal[link]:
                        assumed.add(("L4", k))
                        if snapshots[k] and gold_phase[k] == phase[k]:
                            verified.add(("L4", k))
                    if snapshots[k]:
                        counts["eligible"] += 1
                        counts["reproduced"] += int((target[link] ^ phase[k]) == field)
                if original:
                    for view in ("full", "loss"):
                        shown = view == "full" or links[k]
                        snap = view == "full" or snapshots[k]
                        original_events[h, variant, view, k] = (
                            str(src), str(src) if shown else "", str(phase[k]) if snap else "",
                            str(field), verdicts["epoch"], truth if shown else U, truth)
            if cfg.send_gate < 1:
                continue
            assert len(truths) == 3
            decisions = {method: combine(seq) for method, seq in by_method.items()}
            tally(counts, "window", combine(truths), decisions)
            # Independent exhaustive check of all feasible three-send assignments.
            possibilities = {C if tuple(observations) == candidate else D
                             for candidate in product(*all_fields)}
            checked = next(iter(possibilities)) if len(possibilities) == 1 else U
            assert decisions["candidates"] == checked
            assert verified <= assumed <= first
            if first:
                counts["affected"] += 1
                counts["exact_assumed"] += int(assumed == first)
                counts["exact_recorded"] += int(verified == first)
    if original:
        check_archive(original, original_inputs, original_events)
    row = dict(vars(cfg))
    for key in ("older_reads", "hidden_links", "hidden_phases", "eligible", "reproduced"):
        row[key] = counts[key]
    for key in ("affected", "exact_assumed", "exact_recorded"):
        row[key] = counts[key] if cfg.send_gate == 1 else ""
    for unit in ("send", "window"):
        scores = {"D": counts[unit, D], "C": counts[unit, C]}
        for method in METHODS:
            scores[method+"_tp"] = counts[unit, method, D, D]
            scores[method+"_fp"] = counts[unit, method, C, D]
            scores[method+"_U_D"] = counts[unit, method, D, U]
            scores[method+"_U_C"] = counts[unit, method, C, U]
        for key, value in scores.items():
            row[unit+"_"+key] = "" if unit == "window" and cfg.send_gate < 1 else value
    return row


def check_archive(path, inputs, events):
    with (path/"input_histories.csv").open(newline="", encoding="utf-8-sig") as src:
        rows = csv.reader(src)
        next(rows)
        if [tuple(map(int, row)) for row in rows] != inputs:
            raise ValueError("Epoch inputs differ from the baseline archive.")
    with (path/"events.csv").open(newline="", encoding="utf-8-sig") as src:
        keys = ("truth_source", "recorded_source", "snapshot", "captured_bus", "M0", "M1", "truth")
        for row in csv.DictReader(src):
            key = int(row["history"]), row["change"], row["evidence"], int(row["epoch"])
            if events.pop(key, None) != tuple(row[k] for k in keys):
                raise ValueError(f"Transmission differs from baseline at {key}.")
        if events:
            raise ValueError(f"{len(events)} transmissions absent from the baseline.")
    print("Original epoch and transmission records checked.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("rerun/revision/sensitivity.csv"))
    parser.add_argument("--original", type=Path, help="Optional baseline simulation/results directory")
    args = parser.parse_args()
    args.out = check_output(args.out, args.original)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    rows = [evaluate(c, args.original if c.factor == "baseline" else None) for c in settings()]
    base = rows[0]
    assert [base[k] for k in ("window_D", "window_epoch_fp", "window_strict_tp",
                               "window_candidates_tp", "affected", "exact_assumed",
                               "exact_recorded", "eligible")] == [208, 94, 150, 190, 295, 234, 177, 92]
    for row in rows:
        if row["factor"] == "toggle":
            for key in base:
                if key not in ("factor", "toggle"):
                    assert row[key] == base[key]
    with args.out.open("w", newline="", encoding="utf-8") as dst:
        writer = csv.DictWriter(dst, fieldnames=list(base), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} settings to {args.out}.")


if __name__ == "__main__":
    main()
