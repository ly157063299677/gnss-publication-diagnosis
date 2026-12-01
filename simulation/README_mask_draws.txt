Window and replay counts under 64 availability masks
===================================================

From simulation/, run:

    python check_mask_draws.py --results results --out mask_rerun

The input can also be a regenerated results directory. Compare the output with mask_draws/.

The fields, publication choices, windows and 128 histories stay fixed. Draw j uses seed 19074011 + 7919*j for j = 0,...,63. For all 32 epochs, in sorted (history, epoch) order, draw separate retention flags for the source identifier (probability 0.65) and target phase snapshot (0.60). Apply the same mask to the four variants of each history. These 64 draws are additional to the primary mask.

M1 follows visible source identifiers. A discrepant send with a known source and a retained phase is eligible for replay. Scoring compares decisions with the complete field labels. Inconclusive windows count separately from detected discrepancies.

by_draw.csv records the seed and the three counts for each mask. summary.json reports cohort sizes, ranges, medians and interpolated 2.5th and 97.5th percentiles. The percentiles describe variation across masks on the same histories.
