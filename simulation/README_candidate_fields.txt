Field comparisons with a missing publication identifier
=====================================================

From simulation/, run:

    python check_candidate_fields.py --results results --out candidate_rerun

Use --results rerun to read a regenerated experiment. Compare the files with candidate_fields/.

At epoch k the scheduler can read k or k-1. The classifier sees the nominal bits of both publications, the reference phase, the captured bit and the recorded identifier. A visible identifier selects the source for both strict_link and candidate_field. With the identifier missing, strict_link returns inconclusive. candidate_field compares both predicted fields with the capture. If both comparisons agree on the verdict, that verdict holds for either source. If the verdicts differ, the send remains inconclusive.

A field verdict can resolve the content comparison while leaving the source unknown. Localization still needs the dependency link, and replay needs the target phase. This test assumes that both publications are available and that they exhaust the feasible sources. The nominal phase used for field comparison comes from the reference.

fixed_current (M0) selects k. fixed_previous selects k-1 at every send and uses the current send's reference phase. A window is discrepant if any send differs, consistent if all agree, and inconclusive otherwise. A separate check enumerates every feasible assignment to the three sends, including repeated use of a publication. The unmasked links are used afterward to score the verdicts and check the archived M0 and M1 results.

events.csv contains each send's candidate values, reference phase, visible identifier, captured bit, four verdicts and verified status. windows.csv aggregates those decisions for each view of the same 512 windows. summary.json gives verdict counts, changes from strict_link to candidate_field, and counts of missing links both by send row and by distinct history/epoch position. Variants of a history share the same mask.
