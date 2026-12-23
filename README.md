# GNSS status publication and bus encoding

Simulation and data for *Tracing GNSS Integrity Status from Publication to Bus Encoding in a Two-Stage Software Simulation*.

A status producer can commit a new value after the encoder has read the previous one. To see how that affects diagnosis, the simulation records the version read, the bit sent and the encoder phase. It then runs the same comparisons with some of those records hidden.

The baseline cited in the paper is [commit a31210a](https://github.com/ly157063299677/gnss-publication-diagnosis/tree/a31210a). This version keeps the baseline generator and archived traces and adds the analyses in Sections S8 and S9, a paired window audit and seven table exports.

## Reproduce the results

Use Python 3.9 or newer. From the repository root, run

```console
python reproduce_all.py
```

The numerical analyses use the Python standard library. The command regenerates 128 input histories, applies four conditions per history and scores the same 512 windows with complete and masked records. It compares the regenerated results with the archives and checks three worked examples. A successful run ends with

```text
Verified 20 baseline files, 11 revision files and 3 worked examples.
```

Outputs go to `rerun/`. Use `--out PATH` for a separate run. Keep Python assertions enabled. The baseline manifest checks the source bytes of `simulation/run_study.py`, so preserve its LF line endings.

## Find a result

| Paper | Files and interpretation |
| --- | --- |
| Sections 4 and 5 | [Model, records and scoring](simulation/README.txt) and [baseline traces](simulation/results/) |
| Section 5.1, Figure 3 and Table 5 | [Transmission and window counts](simulation/revision/results/table_5.csv) and [paired checks](simulation/revision/results/paired_checks.json) |
| Section 5.2, Figure 4 and Table 6 | [Phase evidence and replay](simulation/revision/results/table_6.csv) and [event records](simulation/results/events.csv) for H000 at epoch 17 |
| Sections S5 and S6 | [Phase and onset](simulation/README_phase_and_onset.txt), [candidate fields](simulation/README_candidate_fields.txt), [repeated masks](simulation/README_mask_draws.txt) and [incorrect identifiers](simulation/README_link_integrity.txt) |
| Sections S8 and S9, Tables S4–S8 | [Additional analyses and commands](simulation/revision/README.md) and [archived tables](simulation/revision/results/) |
| First observable divergence and replay | [Pseudocode](algorithm/first_divergence.md) and [worked examples](worked_example/README.txt) |

## Recreate Figures 3 and 4

Only the figure script needs ReportLab (tested with 4.4.9).

```console
python -m pip install reportlab
python figures/plot_results.py --output figure_output
```

The two vector PDFs use the archived records by default. Append `--results rerun/results` to plot a fresh run. Figure 3 counts three-transmission windows. Figure 4 uses phase 1 at transmission 17 in history H000. The separate example named `figure4_*` in `worked_example/` uses phase 0.
