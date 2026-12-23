"""Export manuscript Tables 5–6 and supplementary Tables S4–S8 as CSV."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from revision_io import check_output


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def one(rows, **keys):
    matches = [r for r in rows if all(r[k] == v for k, v in keys.items())]
    if len(matches) != 1:
        raise ValueError(f"Expected one record for {keys}, got {len(matches)}")
    return matches[0]


def ratio(n, total):
    return f"{n}/{total}"


def verdicts(row, unit, rule):
    """Detections and false alarms have different denominators. U pools both."""
    prefix = f"{unit}_{rule}_"
    return [ratio(row[prefix + "tp"], row[unit + "_D"]),
            ratio(row[prefix + "fp"], row[unit + "_C"]),
            int(row[prefix + "U_D"]) + int(row[prefix + "U_C"])]


def field_table(results, base):
    events = read_csv(results / "events.csv")
    windows = read_csv(results / "scenarios.csv")

    def recorded(rule, view):
        cells = []
        for rows in (events, windows):
            counts = Counter((r["truth"], r[rule]) for r in rows if r["evidence"] == view)
            for truth in ("discrepant", "consistent"):
                total = sum(n for (label, _), n in counts.items() if label == truth)
                cells.append(ratio(counts[truth, "discrepant"], total))
            cells.append(sum(n for (_, verdict), n in counts.items() if verdict == "inconclusive"))
        return cells

    def simulated(rule):
        return verdicts(base, "send", rule) + verdicts(base, "window", rule)

    epoch = recorded("M0", "full")
    masked = recorded("M1", "loss")
    if epoch != recorded("M0", "loss") or epoch != simulated("epoch") or masked != simulated("strict"):
        raise ValueError("M0 or M1 counts disagree between the baseline and sensitivity analysis")
    return [
        ["Rule and records", "Tx detected", "Tx false alarms", "Tx U",
         "Windows detected", "Window false alarms", "Window U"],
        ["M0, either view", *epoch],
        ["M1, complete", *recorded("M1", "full")],
        ["M1, masked", *masked],
        ["Candidates, masked", *simulated("candidates")],
        ["Last lag, masked", *simulated("last_lag")],
    ]


def endpoint_table(baseline):
    metrics = json.loads((baseline / "results" / "metrics.json").read_text(encoding="utf-8"))
    phases = json.loads((baseline / "phase_checks" / "phase_localization.json").read_text(encoding="utf-8"))
    columns = []
    for view in ("full", "loss"):
        loc = metrics[view]["localization"]
        replay = metrics[view]["replay"]
        outcome = replay["outcomes"]
        phase = phases[view]
        total = loc["all_truth_nonempty"]
        if total != phase["nonempty_truth_windows"]:
            raise ValueError(f"Localization denominators differ for {view}")
        if outcome["matches_target"] + outcome["persists"] != replay["eligible"]:
            raise ValueError(f"Replay outcomes do not sum to eligible sends for {view}")
        columns.append([
            ratio(loc["exact_among_all"], total),
            ratio(loc["nonempty_among_all"], total),
            ratio(phase["exact"], total),
            ratio(phase["at_least_one"], total),
            ratio(replay["eligible"], replay["truth_discrepant_transmissions"]),
            f"{outcome['matches_target']} / {outcome['persists']}",
        ])
    labels = [
        ("Exact, base", "Window", "Exact set under the shared-phase assumption"),
        ("Any, base", "Window", "At least one point under the base rule"),
        ("Exact, phase checked", "Window", "L4 assignment requires observed phase agreement"),
        ("Any, phase checked", "Window", "At least one point under the stricter rule"),
        ("Replay eligible", "Send", "All truly discrepant transmissions"),
        ("Matches / persists", "Send", "Two outcomes among eligible replays"),
    ]
    rows = [["Endpoint", "Unit", "Full", "Masked", "Cohort or interpretation"]]
    for i, (label, unit, note) in enumerate(labels):
        rows.append([label, unit, columns[0][i], columns[1][i], note])
    return rows


def sensitivity_tables(rows, base):
    def sweep(factor, key=None, include_base=True):
        subset = [r for r in rows if r["factor"] == factor]
        if include_base:
            subset.append(base)
        return sorted(subset, key=lambda r: float(r[key or factor]))

    def comparisons(r, unit):
        return [*verdicts(r, unit, "epoch")[:2], verdicts(r, unit, "strict")[0],
                verdicts(r, unit, "candidates")[0]]

    s4 = [["p", "D", "K", "M0 detected", "M0 false alarms", "M1 detected",
           "Candidates detected", "Candidates U"]]
    for r in (sweep("older") + sweep("depth", include_base=False)
              + sweep("support_only", "support", include_base=False)):
        s4.append([f"{float(r['older']):.2f}", r["depth"], r["support"],
                   *comparisons(r, "window"), verdicts(r, "window", "candidates")[2]])

    s5 = [["Hidden record", "Probability", f"M1 detected /{base['window_D']}",
           f"Candidates detected /{base['window_D']}", f"M2 exact /{base['affected']}",
           f"M3 eligible /{base['send_D']}"]]
    for factor, label in (("hide_link", "Source ID"), ("hide_phase", "Phase")):
        for r in sweep(factor):
            if any(r[k] != base[k] for k in ("window_D", "affected", "send_D")):
                raise ValueError(f"Masking changed a denominator in {factor}")
            s5.append([label, f"{float(r[factor]):.2f}", r["window_strict_tp"],
                       r["window_candidates_tp"], r["exact_recorded"], r["eligible"]])

    s6 = [["Retention", "Retained", "M0 detected", "M0 false alarms",
           "M1 detected", "Candidates detected"]]
    for r in sweep("send_gate"):
        s6.append([f"{float(r['send_gate']):.2f}", int(r["send_D"]) + int(r["send_C"]),
                   *comparisons(r, "send")])
    return {"S4": s4, "S5": s5, "S6": s6}


def localization_tables(rows, base):
    def select(view, pairing, offset="none"):
        row = one(rows, view=view, pairing=pairing, phase="recorded", hidden_target_offset=offset)
        if (row["nonempty_truth"] != base["affected"] or
                int(row["windows"]) != int(base["window_D"]) + int(base["window_C"]) or
                int(row["windows"]) != int(row["nonempty_truth"]) + int(row["empty_truth"])):
            raise ValueError("Localization and sensitivity cohorts disagree")
        return row

    ref = select("full", "linked")
    s7 = [["Trace", "Source rule", f"Exact sets /{ref['nonempty_truth']}",
           f"Missing a point /{ref['nonempty_truth']}", f"Extra point /{ref['windows']}",
           f"Extra point in empty sets /{ref['empty_truth']}"]]
    for view, trace in (("full", "Complete"), ("loss", "Masked")):
        for pairing, rule in (("epoch", "Epoch"), ("fallback", "Fallback"), ("linked", "Strict")):
            if view == "full" and pairing == "fallback":
                continue  # No missing source identifiers in the complete view.
            r = select(view, pairing)
            s7.append([trace, rule, r["exact_nonempty"], r["windows_missing_node"],
                       r["windows_extra_node"], r["empty_truth_with_node"]])
    s8 = [["Target publication withheld", f"Exact sets /{ref['nonempty_truth']}",
           f"Eligible replays /{base['send_D']}"]]
    for offset, label in (("none", "None"), ("-1", "One epoch before onset"), ("0", "At onset"),
                          ("1", "One epoch after onset"), ("2", "Two epochs after onset")):
        r = select("full", "linked", offset)
        s8.append([label, r["exact_nonempty"], r["M3_eligible_sends"]])
    return {"S7": s7, "S8": s8}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis", type=Path, required=True,
                        help="Directory with sensitivity.csv and localization_comparison.csv")
    parser.add_argument("--baseline", type=Path, required=True,
                        help="Directory with results/ and phase_checks/")
    parser.add_argument("--out", type=Path, required=True, help="Directory for table CSV files")
    args = parser.parse_args()
    args.out = check_output(args.out, args.baseline / "results", args.baseline / "phase_checks")
    rows = read_csv(args.analysis / "sensitivity.csv")
    localization = read_csv(args.analysis / "localization_comparison.csv")
    base = one(rows, factor="baseline")
    tables = {
        "5": field_table(args.baseline / "results", base),
        "6": endpoint_table(args.baseline),
        **sensitivity_tables(rows, base),
        **localization_tables(localization, base),
    }
    args.out.mkdir(parents=True, exist_ok=True)
    for number, table in tables.items():
        with (args.out / f"table_{number}.csv").open("w", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(table)
    print(f"Exported {len(tables)} tables to {args.out}.")


if __name__ == "__main__":
    main()
