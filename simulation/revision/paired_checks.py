"""Trace the paired differences reported in Sections 5.1, 5.2 and S9.

Each history/condition contributes one three-transmission window. The complete
and masked views of that window are paired by their identifiers. M0 uses the
current epoch. Both localization rules require recorded phase agreement at L4.
"""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from compare_localization import diagnose, read_csv
from revision_io import check_output


def indexed(rows, fields):
    """Reject duplicates instead of letting a second observation replace the first."""
    index = {}
    for row in rows:
        key = tuple(row[field] for field in fields)
        if key in index:
            raise ValueError(f"Duplicate {fields}: {key}")
        index[key] = row
    return index


def check(condition, case, error):
    if not condition:
        raise ValueError(f"{case}: {error}")


def label(flag):
    return "discrepant" if flag else "consistent"


def joined(values):
    return ";".join(str(v) for v in sorted(values))


def paired_windows(results):
    fields = ("history", "change")
    scenarios = indexed(read_csv(results / "scenarios.csv"), fields + ("evidence",))
    events = indexed(read_csv(results / "events.csv"), ("scenario", "transmission"))
    records = indexed(read_csv(results / "publications.csv"), fields + ("publication",))
    pairs = sorted({(h, c) for h, c, _ in scenarios}, key=lambda pair: (int(pair[0]), pair[1]))
    check(pairs, results, "empty scenario file")

    for h, change in pairs:
        full = scenarios.pop((h, change, "full"))
        masked = scenarios.pop((h, change, "loss"))
        case = full["scenario"]
        onset = int(full["onset"])
        for field in ("onset", "truth", "M0", "truth_first"):
            check(full[field] == masked[field], case, f"views differ in {field}")

        pubs = {}
        for j in range(onset - 1, onset + 3):
            row = records.pop((h, change, str(j)))
            check(row["onset"] == full["onset"], case, "publication onset mismatch")
            check(row["reference_value"] == row["oracle_nominal_value"], case,
                  "reference and nominal publication disagree")
            pubs[j] = (int(row["reference_value"]), int(row["target_value"]))

        sends, observed = [], []
        truth, epoch = set(), set()
        for k in range(onset, onset + 3):
            event = events.pop((case, str(k)))
            loss = events.pop((masked["scenario"], str(k)))
            for field in ("history", "change", "onset", "epoch", "captured_bus",
                          "reference_phase", "truth_source", "truth", "M0"):
                check(event[field] == loss[field], case, f"transmission {k} differs in {field}")
            check(event["history"] == h and event["change"] == change
                  and event["onset"] == full["onset"] and int(event["epoch"]) == k,
                  case, f"incorrect event key at transmission {k}")
            source = int(event["truth_source"])
            phase = int(event["reference_phase"])
            value = int(event["captured_bus"])
            check(source in (k - 1, k) and event["recorded_source"] == str(source)
                  and event["snapshot"] == str(phase), case, f"incomplete record for {k}")
            check(loss["recorded_source"] in ("", str(source))
                  and loss["snapshot"] in ("", str(phase)), case, f"invalid mask at {k}")

            # Recompute both comparisons on the same field. Use the true source
            # only to score a transmission and validate the complete view.
            if value != (pubs[source][0] ^ phase):
                truth.add(k)
            if value != (pubs[k][0] ^ phase):
                epoch.add(k)
            check(event["truth"] == label(k in truth) and event["M0"] == label(k in epoch),
                  case, f"transmission verdict mismatch at {k}")
            sends.append((k, source, value, phase, phase))
            link = int(loss["recorded_source"]) if loss["recorded_source"] else None
            snapshot = int(loss["snapshot"]) if loss["snapshot"] else None
            observed.append((k, link, value, phase, snapshot))

        check(full["truth"] == label(truth) and full["M0"] == label(epoch),
              case, "window verdict mismatch")
        oracle = set(filter(None, full["truth_first"].split(";")))
        check(diagnose(pubs, sends, "linked", "recorded") == oracle,
              case, "complete localization differs from oracle")
        strict = diagnose(pubs, observed, "linked", "recorded")
        fallback = diagnose(pubs, observed, "fallback", "recorded")
        check(strict <= oracle and strict <= fallback, case, "invalid strict assignment")
        outcome = {
            (True, True): "both",
            (False, True): "fallback_only",
            (True, False): "strict_only",
            (False, False): "neither",
        }[strict == oracle, fallback == oracle] if oracle else "empty_oracle"

        yield dict(
            history=h, change=change, onset=onset,
            full_scenario=case, masked_scenario=masked["scenario"],
            window_truth=label(truth), M0_window=label(epoch),
            discrepant_tx=joined(truth), M0_flagged_tx=joined(epoch),
            false_alarm_tx=joined(epoch - truth), missed_tx=joined(truth - epoch),
            false_alarms=len(epoch - truth), misses=len(truth - epoch),
            second_miss_after_first_detection=int(onset + 1 in truth - epoch
                                                  and onset in truth & epoch),
            oracle_nodes=joined(oracle), strict_nodes=joined(strict),
            fallback_nodes=joined(fallback), fallback_extra_nodes=joined(fallback - oracle),
            exact_pair=outcome,
        )

    check(not (scenarios or events or records), results, "unpaired records in input")


def summarize(rows):
    consistent = [row for row in rows if row["window_truth"] == "consistent"]
    window_fp = sum(row["M0_window"] == "discrepant" for row in consistent)
    false_alarms = sum(row["false_alarms"] for row in rows)
    in_consistent = sum(row["false_alarms"] for row in consistent)
    misses = sum(row["misses"] for row in rows)
    cells = Counter(row["exact_pair"] for row in rows)
    extras = [row for row in rows if row["fallback_extra_nodes"]]
    empty_extra = sum(row["exact_pair"] == "empty_oracle" for row in extras)
    return {
        "windows": len(rows),
        "transmissions": 3 * len(rows),
        "M0": {
            "consistent_windows": len(consistent),
            "false_positive_windows": window_fp,
            "false_alarm_transmissions": false_alarms,
            "false_alarms_in_consistent_windows": in_consistent,
            "false_alarms_in_discrepant_windows": false_alarms - in_consistent,
            "missed_transmissions": misses,
            "second_misses_after_first_detection": sum(
                row["second_miss_after_first_detection"] for row in rows),
        },
        "masked_localization": {
            "nonempty_oracle_windows": len(rows) - cells["empty_oracle"],
            "empty_oracle_windows": cells["empty_oracle"],
            "exact_on_nonempty": {name: cells[name] for name in
                                  ("both", "fallback_only", "strict_only", "neither")},
            "strict_exact": cells["both"] + cells["strict_only"],
            "fallback_exact": cells["both"] + cells["fallback_only"],
            "net_gain": cells["fallback_only"] - cells["strict_only"],
            "fallback_windows_with_extra_points": len(extras),
            "extra_in_empty_oracle_windows": empty_extra,
            "extra_in_nonempty_oracle_windows": len(extras) - empty_extra,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out = check_output(args.out, args.results)
    rows = list(paired_windows(args.results))
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "paired_windows.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    with (args.out / "paired_checks.json").open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(summarize(rows), stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
