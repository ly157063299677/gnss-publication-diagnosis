# GNSS publication and bus-encoding simulation

An airborne receiver can publish a new integrity status while a transmission still uses the preceding status. This repository contains the simulation, traces and worked examples for *Localizing Integrity Status Discrepancies in Airborne GNSS Receivers: A Simulation of State Publication and Bus Encoding*.

## Reproduce the study

From this directory, run:

```console
python reproduce_all.py
```

Use Python 3.9 or later. The numerical analyses use the standard library. The command generates 128 input histories, scores four variants of each history and runs five sensitivity checks. It compares 20 CSV and JSON files with the archived results and checks three worked examples. Outputs go to `rerun/`; use `--out PATH` to choose another directory.

| To inspect | Start here |
| --- | --- |
| Inputs, publication records, sends and window verdicts | [Simulation and file guide](simulation/README.txt) |
| Missing identifiers, phase evidence, onset selection and identifier substitutions | [Analysis scripts](simulation/) |
| First observable divergence and unresolved dependency paths | [Localization pseudocode](algorithm/first_divergence.md) |
| A repeated publication, a missing comparison and a one-step encoder replay | [Worked examples](worked_example/README.txt) |

## Recreate Figures 3 and 4

Run the plotter from this directory. It uses ReportLab (tested with 4.4.9).

```console
python -m pip install reportlab
python figures/plot_results.py --output figure_output
```

The two vector PDFs use the archived records by default. To plot a fresh run, append `--results rerun/results`. Figure 3 counts three-send windows. Figure 4 shows transmission 17 in history H000, where the encoder phase is 1. The worked example with similar filenames uses phase 0.
