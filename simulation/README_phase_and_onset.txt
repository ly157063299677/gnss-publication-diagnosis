Encoder phase and choice of window onset
========================================

From simulation/, run:

    python check_phase.py --results results --out phase_rerun
    python check_onset.py --results results --out onset_rerun

Both scripts accept --results rerun for regenerated records.

check_phase.py adds one requirement to the L4 localization rule. To name an encoder send as a first discrepancy, the source link must identify a matching publication, the target phase snapshot must match the reference phase, and the captured field must differ. A missing phase leaves that conclusion open. All L3 publication comparisons remain available. The simulator keeps the target and reference phases equal, so this check measures the effect of requiring a phase record. Results are in phase_checks/phase_localization.csv and phase_checks/phase_localization.json.

In the primary metrics.json, fully_observed counts windows with a nonempty oracle set and all three source links. A window can qualify with missing phase snapshots. correct_on_eligible compares replay results with the specified one-bit mapping on the recorded inputs. A candidate-field verdict supplies neither a source identifier nor a target phase.

check_onset.py splits M0 false positives by onset policy. Even-numbered histories preferentially use a latch transition; odd-numbered histories use a uniform onset. Each rate uses the oracle-consistent windows in its own stratum. The script scores each window once under complete evidence because M0 ignores the masks. The two strata contain different histories. Counts are in onset_strata/summary.json.
