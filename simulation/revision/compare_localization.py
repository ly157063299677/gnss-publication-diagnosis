"""Compare first-divergence sets on the original, unmodified simulation logs.

Python 3.9+, standard library. From the repository root:
python simulation/revision/compare_localization.py --results simulation/results
The output contains one row per rule/view/checkpoint mask, never per replicate.
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

from revision_io import check_output


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_trials(results):
    publications = defaultdict(dict)
    for row in read_csv(results / "publications.csv"):
        group = (row["history"], row["change"])
        publications[group][int(row["publication"])] = (
            int(row["reference_value"]), int(row["target_value"])
        )

    events = defaultdict(list)
    for row in read_csv(results / "events.csv"):
        events[row["scenario"]].append((
            int(row["transmission"]),
            int(row["recorded_source"]) if row["recorded_source"] else None,
            int(row["captured_bus"]),
            int(row["reference_phase"]),
            int(row["snapshot"]) if row["snapshot"] else None,
        ))

    by_view = defaultdict(list)
    for row in read_csv(results / "scenarios.csv"):
        pubs = publications[row["history"], row["change"]]
        sends = sorted(events[row["scenario"]])
        start = sends[0][0]
        assert set(pubs) == set(range(start - 1, start + 3))
        assert [s[0] for s in sends] == list(range(start, start + 3))
        # The pristine oracle is used only for scoring, outside the rule.
        expected = set(filter(None, row["truth_first"].split(";")))
        by_view[row["evidence"]].append((pubs, sends, expected))
    return by_view


def diagnose(visible, sends, pairing, gate):
    """Only visible L3 pairs and the assigned view of each transmission enter."""
    found = {f"L3:{k}" for k, (ref, target) in visible.items() if target is not None and ref != target}
    for k, recorded, field, phase, snapshot in sends:
        if gate == "recorded" and snapshot != phase:
            continue
        source = recorded
        if pairing == "epoch" or (pairing == "fallback" and recorded is None):
            source = k
        if source not in visible:
            continue
        ref, target = visible[source]
        if target is not None and ref == target and field != (ref ^ phase):
            found.add(f"L4:{k}")
    return found


def score(trials, view, pairing, gate, omitted="none"):
    positives = exact = missed = extra = extra_in_negatives = 0
    replayable = 0
    for pubs, sends, expected in trials:
        visible = pubs.copy()
        # Keep the nominal value and mask only the observed target (Section S9).
        if omitted != "none":
            hidden = list(pubs) if omitted == "all" else [sends[0][0] + omitted]
            for index in hidden:
                visible[index] = (pubs[index][0], None)
        found = diagnose(visible, sends, pairing, gate)
        positives += bool(expected)
        exact += bool(expected) and found == expected
        missed += bool(expected - found)
        extra += bool(found - expected)
        extra_in_negatives += not expected and bool(found)
        if pairing == "linked":
            # M3 requires the actual target input even when the field is known.
            for _, recorded, field, phase, snapshot in sends:
                if recorded in visible and snapshot is not None:
                    ref, target = visible[recorded]
                    if target is not None:
                        replayable += field != (ref ^ phase)
    return dict(
        view=view, pairing=pairing, phase=gate, hidden_target_offset=omitted,
        windows=len(trials), nonempty_truth=positives, exact_nonempty=exact,
        windows_missing_node=missed, windows_extra_node=extra,
        empty_truth=len(trials) - positives, empty_truth_with_node=extra_in_negatives,
        M3_eligible_sends=replayable if pairing == "linked" else "",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("rerun/revision/localization_comparison.csv"))
    args = parser.parse_args()
    args.out = check_output(args.out, args.results)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for view, trials in load_trials(args.results).items():
        for gate in ("assumed", "recorded"):
            rows.append(score(trials, view, "epoch", gate))
            if view == "loss":
                rows.append(score(trials, view, "fallback", gate))
            for omitted in ("none", -1, 0, 1, 2, "all"):
                row = score(trials, view, "linked", gate, omitted)
                assert row["windows_extra_node"] == 0
                rows.append(row)
    with args.out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
