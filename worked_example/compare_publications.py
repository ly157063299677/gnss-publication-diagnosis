"""Compare positional and source-linked pairing on two successive sends."""
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent


def compare(value, expected):
    return "agree" if value == expected else "differ"


def evaluate(design):
    pubs = design["reference_publications"]
    by_id = {p["id"]: p["value"] for p in pubs}
    complete = design["target_occurrences"]
    results = []
    for c in design["cases"]:
        values = [0, c["second_value"]]
        # The observation-only view omits the true second source when masked.
        visible = [complete[0]["source"], complete[1]["source"] if c["expose_second_source"] else None]
        groups = [[key] if key is not None else list(by_id) for key in visible]
        linked = [compare(v, by_id[g[0]]) if len(g) == 1 else "inconclusive"
                  for v, g in zip(values, groups)]
        # Compute the oracle from the unmasked fixture separately.
        truth = [compare(v, by_id[t["source"]]) for v, t in zip(values, complete)]
        ordered = [compare(v, p["value"]) for v, p in zip(values, pubs)]
        results.append(dict(case=c["id"],truth=truth,order_comparison=ordered,
                            linked_comparison=linked,second_source_candidates=groups[1]))
    return results


if __name__ == "__main__":
    results = evaluate(json.loads((HERE/"publication_cases.json").read_text(encoding="utf-8")))
    expected = json.loads((HERE/"publication_expected.json").read_text(encoding="utf-8"))
    if results != expected:
        raise SystemExit("Result differs from publication_expected.json")
    print(json.dumps(results, indent=2))
