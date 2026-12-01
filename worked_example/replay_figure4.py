"""Replay the one-bit encoder fixtures with phase zero."""
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent


def encode(publication, initial_state, invert):
    # The retained one-bit phase represents required encoder context. At the
    # specified zero phase, the two rules reduce to identity and complement.
    return publication ^ initial_state ^ int(invert)


def original_runs(design, case):
    r = design["published_reference"]
    t = r ^ int(case["change_state"])
    z = design["reset_state"]
    return (r, t, encode(r, z, design["reference_inverts"]),
            encode(t, z, case["target_inverts"]))


def replay_decision(reference_input, target_input, y_ref, y_target, snapshot, reference_inverts):
    # Replay uses the recorded input and the retained phase.
    if y_ref == y_target:
        return None, "no_output_discrepancy"
    if snapshot is None:
        return None, "inconclusive_missing_state"
    y_local = encode(target_input, snapshot, reference_inverts)
    if y_local != y_target:
        return y_local, "persistent_discrepancy"
    if reference_input != target_input:
        return y_local, "consistent_with_upstream_propagation"
    return y_local, "match_without_upstream_input_discrepancy"


def run(design):
    out = []
    for case in design["cases"]:
        r, t, yr, yt = original_runs(design, case)
        # Build the diagnostic view for this case.
        snapshot = design["reset_state"] if case["restore_available"] else None
        yl, outcome = replay_decision(r, t, yr, yt, snapshot, design["reference_inverts"])
        out.append(dict(case=case["id"], v_ref=r, v_target=t, y_ref=yr,
                        y_target=yt, y_local=yl, outcome=outcome))
    return out


if __name__ == "__main__":
    calculated = run(json.loads((HERE/"figure4_cases.json").read_text(encoding="utf-8")))
    expected = json.loads((HERE/"figure4_expected.json").read_text(encoding="utf-8"))
    if calculated != expected:
        raise SystemExit("Results differ from independently specified figure4_expected.json")
    print(json.dumps(calculated, indent=2))
