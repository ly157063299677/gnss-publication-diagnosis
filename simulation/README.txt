Publication and bus-encoding simulation
======================================

The simulation starts at the L3 status publication and ends at the one-bit L4 output. A generated integer margin drives the monitor. Epoch and send indices count events. The model uses neither RF samples nor measured receiver timing.

Run from simulation/ with Python 3.9 or later:

    python run_study.py --out rerun
    python verify_outputs.py --out rerun

The second script reads the exported CSVs and checks them against a separate calculation. The archived run is in results/. To run all checks together, use reproduce_all.py in the repository root.

Histories and windows
---------------------
Each of 128 histories contains 32 epochs. The initial margin is drawn uniformly from -8 to 8. At each epoch the margin becomes floor(3 * previous_margin / 4) plus a uniform integer from -9 to 9. The latch starts at zero. Two successive nonnegative margins set it; two successive negative margins clear it. Otherwise it holds its previous value. The encoder starts with a random phase bit. Before each send the phase toggles with probability 0.20. The nominal field is the published bit XOR the current phase.

There is one send per epoch. It reads the preceding publication with probability 0.30 and the current publication otherwise. A publication can therefore be sent twice or skipped. Each history contributes one three-send window with onset in epochs 6 through 29 (zero-based). Even-numbered histories use a randomly selected latch transition when one is available and a uniform onset otherwise. Odd-numbered histories use a uniform onset.

Each history supplies four variants. S1 is nominal. S3 copies the preceding latch value into the onset publication for one epoch; subsequent latch state follows the original history. S4 complements the mapping on every send that reads the onset publication. S5 applies both changes. A changed publication can go unsent, and two changes can cancel at the output. Window truth therefore comes from the captured fields and their actual sources.

The 512 variant windows are scored twice, giving 1,024 window records. The complete view retains each link and target phase snapshot. The masked view drops links with probability 0.35 and snapshots with probability 0.40, using separate draws. All four variants of a history share a mask. Four paired publication slots remain visible. The independent sampling unit is the history. These probabilities are settings of the simulation.

Diagnostic rules
----------------
The scoring calculation derives the nominal latch from the latest pair of like signs and reconstructs the phase from the parity of preceding toggles, including the current epoch. It uses unmasked provenance to identify the nominal field for each capture. The diagnostic rules see the fields available in the selected view.

M0 compares a send at epoch k with publication k. M1 follows the recorded source identifier and leaves a send unresolved when the identifier is missing. A window is discrepant if any send differs, consistent if all three agree, and inconclusive otherwise. M2 and M3 retain M1's output verdict.

M2 compares the four L3 publications and the L4 sends that consume them. It can report an L4 first difference when the field differs and its identified input publication agrees. The oracle uses the actual dependency and observed differences. In metrics.json, fully_observed counts windows with a nonempty oracle set and all three source links. exact_among_all counts exact returned sets over all windows with a nonempty oracle set, including those with partial records.

M3 replays a discrepant send with the reference rule, the actual target publication and the target phase before encoding. A missing source link or phase snapshot prevents this replay; the traces contain no separate target reset and command log. Replay coverage uses discrepant sends as its denominator. A replayed field can match the captured field or leave a discrepancy.

Archived files
--------------
input_histories.csv       4,096 epochs: seed, margin, control toggle, schedule, masks, nominal publication and phase, and onset.
publications.csv          2,048 candidate publication comparisons, including slots skipped by the send schedule.
scenarios.csv             1,024 window records: truth, method decisions, localization sets and mutation activation. L3:k and L4:k identify publication and send nodes. Semicolons separate nodes; a blank set is empty. changed_pub_sent records whether any send read the onset publication, including in S1.
events.csv                3,072 send records across the two views: fields, recorded links and snapshots, oracle fields, method decisions and replay outcomes. A blank denotes unavailable evidence or a replay that did not run.
metrics.json              Counts for window decisions, localization, send-level replay and masking.
paired_intervals.json     Two paired rate differences with 95% percentile intervals from 4,000 bootstrap draws. Histories are resampled within each onset stratum.
manifest.json             Run settings, counts and the SHA-256 digest of the generator.
schedule_sensitivity.csv  Matched window decisions with the original schedule and with every send reading the current publication.
schedule_sensitivity.json Positive-report counts for M0 and M1 by each schedule's own oracle class. The current-only control keeps the draws, input, onset, phase and variants fixed, then recalculates truth under the new schedule.

The five check_*.py scripts read these same records. Their commands and output columns are described in README_candidate_fields.txt, README_phase_and_onset.txt, README_mask_draws.txt and README_link_integrity.txt.

For the depth, retention, phase, visibility and source-selection comparisons in Sections S8 and S9, see revision/README.md. The repository root command also regenerates Tables 5 and 6 and Tables S4 through S8.
