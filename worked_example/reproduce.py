"""Reproduce the finite, known-topology example of Supplementary Figure S1."""
from graphlib import TopologicalSorter
from itertools import product
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent


def analyze(fixture):
    rows = fixture["nodes"]
    parents = {r["id"]: tuple(r["parents"]) for r in rows}
    observed = {r["id"]: r["decision"] for r in rows}
    root = fixture["boundary"]
    if (len(parents) != len(rows) or {n for n in parents if not parents[n]} != {root}
        or observed[root] != 0 or any(p not in parents for ps in parents.values() for p in ps)
        or any(x not in (0, 1, None) for x in observed.values())):
        raise ValueError("Invalid S1 fixture")
    order = tuple(TopologicalSorter(parents).static_order())
    ancestors = {}
    for n in order:
        ancestors[n] = set(parents[n])
        for p in parents[n]:
            ancestors[n].update(ancestors[p])

    def first(decisions):
        # Check all ancestors, including those upstream of A3.
        return {n for n in order if decisions[n] == 1
                and all(decisions[p] == 0 for p in ancestors[n])}

    missing = sorted(n for n in order if observed[n] is None)
    alternatives = []
    completion_sets = []
    for bits in product((0, 1), repeat=len(missing)):
        assigned = dict(zip(missing, bits))
        candidate = first(dict(observed, **assigned))
        completion_sets.append(candidate)
        alternatives.append({"assignment": assigned, "first": sorted(candidate)})
    confirmed = first(observed)
    common = set.intersection(*completion_sets)
    possible = set.union(*completion_sets)
    # The C4 branch contains the missing comparison at C2.
    endpoints = [n for n in order if observed[n] == 1 and
                 any(observed[p] is None for p in ancestors[n])]
    if len(endpoints) != 1:
        raise ValueError("This path printer expects S1's single unresolved endpoint")
    path = [endpoints[0]]
    while not all(observed[p] == 0 for p in ancestors[path[-1]] | {path[-1]}):
        ps = parents[path[-1]]
        if len(ps) != 1:
            raise ValueError("This path printer expects a linear unresolved S1 branch")
        path.append(ps[0])
    return {
        "partial_trace": {
            "confirmed_first": sorted(confirmed),
            "known_discrepant_descendants": {
                cf: sorted(n for n in order if cf in ancestors[n] and observed[n] == 1)
                for cf in sorted(confirmed)},
            "candidate_path_from_last_verified_boundary": list(reversed(path))},
        "complete_alternatives": alternatives,
        "first_in_every_completion": sorted(common),
        "first_in_some_completion": sorted(possible),
        "possible_but_not_confirmed": sorted(possible - confirmed),
    }


if __name__ == "__main__":
    result = analyze(json.loads((HERE/"figure_s1.json").read_text(encoding="utf-8")))
    expected = json.loads((HERE/"expected.json").read_text(encoding="utf-8"))
    if result != expected:
        raise SystemExit("Result differs from the independently specified expected.json")
    print(json.dumps(result, indent=2))
