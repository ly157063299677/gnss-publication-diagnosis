Incorrect publication identifiers
=================================

From simulation/, run:

    python check_link_integrity.py --results results --out link_rerun

Use --results rerun to read newly generated records. Archived outputs are in link_integrity/.

This check uses the complete mixed-schedule trace. At each distinct history/epoch position, the link shown to the comparator is replaced by the other feasible identifier with probability p (0, 0.01, 0.05 or 0.10). All four variants of a history share the substitution. The captured bit, true source, reference publications and phase stay fixed. Both candidate publications exist at each scored epoch.

The comparator reads the offered identifier, the nominal publication and phase, and the captured bit. A substitution reverses the field verdict exactly when the two publications predict different bits. When they predict the same bit, the verdict stays the same even though the identifier points to the wrong publication.

Conditional window risk
-----------------------
For each send, let a be 1 if the original identifier gives agreement and 0 otherwise. Define b the same way for the alternate identifier. The chance of agreement is (1-p)*a + p*b. With independent substitutions at the three sends, the product q of their agreement probabilities is the probability of a negative window verdict. A truly discrepant window has false-negative probability q; a consistent window has false-positive probability 1-q. The script averages over the 208 discrepant or 304 consistent windows, respectively, and checks the product against all eight substitution patterns. Fractional counts in the summary are expected values for these fixed histories.

The 64 additional draws use seed 88421 + 1009*draw, with draw indexed from 0. Uniform draws follow sorted (history, epoch) order and are reused at all four values of p. The rates describe plausible replacements inside this two-publication schedule with a trusted phase. Hardware corruption frequencies were not measured.

Files
-----
conditional_window_risk.csv   Error probabilities for 512 windows at four values of p.
by_draw.csv                   Substitutions, changed send verdicts and window errors for 64 draws at four values of p.
summary.json                  Denominators, positions where the alternative changes the field, expected errors and draw summaries.
