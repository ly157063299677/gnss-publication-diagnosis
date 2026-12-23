# Schedule sensitivity and source selection

Run `python reproduce_all.py` from the repository root to regenerate and verify all results. The four commands below run just these analyses on the archived baseline. Run them in order from the same root.

```console
python simulation/revision/sensitivity.py --original simulation/results --out rerun/revision/sensitivity.csv
python simulation/revision/compare_localization.py --results simulation/results --out rerun/revision/localization_comparison.csv
python simulation/revision/paired_checks.py --results simulation/results --out rerun/revision
python simulation/revision/export_tables.py --analysis rerun/revision --baseline simulation --out rerun/revision
```

The [archive](results/) contains the four analysis files and seven tables. The commands write a separate copy under `rerun/revision/`. Use a text editor or import fraction columns as text to keep spreadsheet software from converting ratios to dates.

## Trace a reported count

| Result | How it is calculated |
| --- | --- |
| [Table 5](results/table_5.csv) | M0 and M1 come from the event and scenario logs. The candidate and last-lag rules use the same masked sends. U counts inconclusive cases in both oracle classes. |
| [Table 6](results/table_6.csv) | The base localization rule assumes a common phase. The phase check requires a matching target snapshot at L4. Replay uses the actual target input and pre-encoding phase. |
| [Table S4](results/table_S4.csv) | Vary the earlier-read probability, then retained depth D, then the number of candidate versions K at fixed reads. Each changed schedule gets its own oracle labels. |
| [Table S5](results/table_S5.csv) | Change one mask at a time. The first block fixes the phase mask at 0.40 and the second fixes the source mask at 0.35. Both include the baseline. |
| [Table S6](results/table_S6.csv) | Drop outputs after encoding without retry. The unit is a retained transmission. |
| [Table S7](results/table_S7.csv) | Use recorded phase agreement for all rules. Compare current-epoch, fallback and strict source selection against the same oracle. |
| [Table S8](results/table_S8.csv) | Hide one target publication relative to onset in otherwise complete traces. Keep its reference value, source identifier, phase and capture. |

The 128 histories are the independent units. Four variants per history give 512 windows and 1,536 transmissions. The complete and masked views describe the same runs. Detection uses 208 discrepant windows in the baseline. Exact localization uses 295 windows with a nonempty oracle set. Replay eligibility uses 268 discrepant transmissions. A change can be visible in a publication even when the three transmitted fields agree.

## Read the intermediate files

[**sensitivity.csv**](results/sensitivity.csv) has 21 settings including the baseline. The baseline check compares 4,096 input records and selected fields in all 3,072 transmission records across both views. The script reuses the original random draws and checks unanimous candidate verdicts by enumerating feasible field sequences. Read depth permits skips and repeats. It does not impose FIFO service. In the `support_only` rows only K changes. In the `send_gate` rows a separate random stream controls retention, so window scores are blank. The module docstring defines the remaining column names.

[**localization_comparison.csv**](results/localization_comparison.csv) has 30 combinations of view, source rule, phase requirement and target visibility. The archive uses `full` for complete records and `loss` for masked records. The strict rule is named `linked`. For Table S7 select `phase=recorded` and `hidden_target_offset=none`. For Table S8 select `full`, `linked` and `recorded`, then use offsets `none`, `-1`, `0`, `1` and `2`. The additional `all` row hides every candidate target value. Blank replay cells indicate that the source rule was not used for replay.

[**paired_windows.csv**](results/paired_windows.csv) has one row per history and condition. A semicolon separates multiple transmission indices or nodes within a field. Filter `misses` for positive counts to find missed transmissions. The `exact_pair` column distinguishes windows where both localization rules were exact, only one was exact, neither was exact or the oracle was empty.

[**paired_checks.json**](results/paired_checks.json) splits the 120 M0 false alarms into 98 in consistent windows and 22 in discrepant windows. It also records four misses on the second transmission after detection on the first. Among the 295 affected windows, 170 exact sets were common to both rules, 31 were unique to fallback and 7 to strict pairing. Neither rule was exact in the other 87. The fallback introduced unsupported points in 20 windows, 13 of which had an empty oracle set.
