# Dependency-based divergence localization

Section 3.4 traces discrepancies along the dependencies between records. The pseudocode covers unresolved links and cycles. The numerical experiment follows publications from L3 to the L4 sends that read them.

Input: Associated reference and target records; comparison outcomes D; dependency mappings; acquisition-quality information Q; diagnostic boundary ℬ.

Output: First-observable-divergence set ℱ; downstream discrepancy sets 𝒟; candidate intervals ℐ with unresolved evidence.

```text
 1. ℱ ← ∅; 𝒟 ← ∅; ℐ ← ∅.
 2. Construct G = (V, E) from the associated records and dependency mappings; retain edge roles, execution sides, and source epochs.
 3. Insert explicit gap nodes for missing records or ambiguous dependencies, with D = ⊥; retain independently confirmed absence outcomes.
 4. Expand cross-epoch references and repeated operations in execution order.
 5. Review cyclic association and dependency mappings; let U contain the nodes in unresolved cycles.
 6. Set H ← U ∪ Desc_{ℬ}(U); G_{R} ← G[V ∖ H].
 7. for each c ∈ H with D(c) = 1 do
 8.     ℐ ← ℐ ∪ CandidateIntervals(c, G, ℬ, Q).
 9. end for
10. for each c in TopologicalOrder(G_{R}) do
11.     if D(c) ≠ 1 then continue.
12.     Evaluate C_{cov}(c) from retained dependencies and acquisition evidence back to ℬ.
13.     if C_{cov}(c) = 1 and D(a) = 0 for every a ∈ Anc_{ℬ}(c) then
14.         ℱ ← ℱ ∪ {c}.
15.     else if C_{cov}(c) = 0 or D(a) = ⊥ for some a ∈ Anc_{ℬ}(c) then
16.         ℐ ← ℐ ∪ CandidateIntervals(c, G, ℬ, Q).
17.     end if
18. end for
19. for each c_{f} ∈ ℱ do
20.     𝒟(c_{f}) ← {c ∈ Desc_{G_{R}}(c_{f}): D(c) = 1}.
21. end for
22. return ℱ, 𝒟, ℐ.
```

CandidateIntervals follows each unresolved branch back to the nearest consistent node with verified ancestry, or to the boundary ℬ. It records the gaps along that path in G. Downstream sets use the resolved graph G_{R}. A confirmed upstream discrepancy rules out the current node as the first divergence, even when another incoming branch has a gap.
