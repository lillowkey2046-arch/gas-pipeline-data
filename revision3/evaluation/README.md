# Diameter classification on the archived pipeline simulations

This retrospective check uses the 1,344 main leak records at the nominal 9.0 MPa and 1,400 × 10⁴ m³/d setting. It preserves the original validation and test cases, with 200 in each. Each held-out partition has 25 sites and eight prescribed final diameters per site. Predictions are in millimetres. See [the Chinese notes](README.zh.md) for the main decisions and limitations.

The experiment asks how well a classifier separates eight final diameters **given a known leak and onset**. A 10 s record can end before the ramp reaches its target. These scores do not estimate detection latency in operations. Model families, some test outcomes and the test segments were already known from earlier work. The exclusions use held-out inputs. Treat the results as checks of a fixed archive on one simulated line. There is no prospective test on a new pipeline.

## How to reproduce

Use Python 3.12 with the versions in [requirements.txt](requirements.txt). Run the commands from this directory. Replace DATA_PROJECT with the directory containing the original pressure ZIP, metadata/split.csv, metadata/manifest.csv and results/fixed/predictions.csv. Use new output paths. No original engineering software or network access is needed with dependencies installed.

```sh
python3 run.py DATA_PROJECT replay_raw --workers 3
python3 score.py replay_raw replay_scores
python3 verify.py DATA_PROJECT replay_raw replay_ambiguity.csv
```

One worker suffices. Each fit uses one deterministic CPU thread. For a fast independent recount using just the supplied predictions and the Python standard library, run `python3 score.py raw recount`. The optional `make_groups.py` accepts the internal 170-label audit table with location, base_cases and cum_pipe_km fields. The bundled [position table](position_groups.csv) suffices for all analysis. It gives group identifiers for the 168 retained nominal locations without naming stations or listing distances. Identifiers are arbitrary and have no coordinate meaning.

## Which comparisons answer which questions?

- **original** reproduces the frozen 60 s evaluation with 944 training cases. The location groups derive from equal cumulative pipe lengths in the supplied engineering template. Valve and station components add no length in that calculation. Distinct nodes can have the same value. This template has yet to be tied to every simulated batch. The group check does not establish actual geographic separation.
- **grouped** excludes 19 training locations whose cumulative length group also occurs in validation or test. The same 792 training cases, 99 per diameter, are used at 10, 30, 60 and 120 s. Nine of the 25 test locations have another node in their group in the original training set. The grouped split removes all such cross-partition group matches.
- **filtered** also removes training cases that exactly match any validation or test case at the complete matrix, raw window or feature level. Equality uses SHA-256 on C-order little-endian float32 bytes. The raw window includes the 39.9 s reference and every 0.1 s sample through the end of the window. Removal uses partition membership, groups and input equality only. The validation and test partitions are unchanged even when they match each other. Train–held-out input overlaps are zero after filtering. At 10 and 30 s, 82 and 17 test feature arrays, respectively, have counterparts in validation. At 60 and 120 s, there are no cross-partition matches after filtering. Near matches are outside this check.
- The **36-channel sensitivity check** at 60 s removes one-based rows 10, 11 and 26 from every record and recomputes both traces and all three hashes. Both the 39- and 36-channel filtered analyses exclude the same two additional 25 mm training cases (S2/P4 and S4/P3). This comparison cannot validate sensor mapping or explain the station behaviour.

## Inputs and scoring

Only numerical pressure traces enter the models. At every integer second from 40 through 40 + T, compute the maximum and mean absolute changes across the retained channels from the 39.9 s reference in kPa. Apply log1p, producing 2 × (T + 1) numbers. Arithmetic uses float64 before storage in float32. Durations are measured from the 40 s action time.

1-NN flattens the two curves and takes the first minimum in archived training order using SciPy cdist with squared Euclidean distance. Summation order matters for a distance tie in the 30 s filtered test at S10/P3, 100 mm. The independent check accumulates squared differences from left to right. A vectorized pairwise reduction can change this prediction and that row's accuracy by 0.5 percentage points.

The single-layer GRU has 32 units. Adaptive average pooling reduces the hidden sequence to six positions. A dense layer with 48 units and ReLU precedes eight class scores. Each fit uses 40 epochs, shuffled batches of up to 64, cross-entropy, AdamW with learning rate 0.003 and weight decay 0.01. The final epoch is used for each seed (11, 23, 47). No checkpoint selection is performed. Macro F1 averages the eight classwise F1 scores. Standard deviations use the sample denominator over three seeds. They describe training variation, not uncertainty across pipelines. The same seed settings and model definitions apply throughout.

## Results and checks

The [fixed-cohort comparison](scores/summary.csv) is the appropriate comparison across window lengths. The filtered cohort changes size and class balance. At 10 s, the filtered data contain only 8 training records for 25 mm but 99 for 600 mm. Performance differences across filtered windows cannot be attributed to time alone.

| Window from onset (s) | Grouped 1-NN accuracy (%) | Grouped GRU accuracy, mean ± SD (%) | Test feature arrays matching training (of 200) | Filtered train size |
|---:|---:|---:|---:|---:|
| 10 | 61.0 | 55.17 ± 3.55 | 90 | 483 |
| 30 | 86.0 | 78.33 ± 3.55 | 22 | 724 |
| 60 | 95.5 | 92.67 ± 3.18 | 3 | 790 |
| 120 | 94.5 | 94.33 ± 0.58 | 0 | 792 |

At 60 s with 790 training runs and 39 channels, 1-NN correctly classified 191 of 200 cases. All nine errors occurred on S1. GRU accuracy averaged 93.50% across all five test segments and 70.83% on S1. With 36 channels, 1-NN accuracy was unchanged and GRU accuracy averaged 94.00%. Three seeds and one held-out segment set do not establish a benefit from removing channels.

[Input ambiguity](ambiguity.csv) groups identical arrays separately in each held-out partition. Within each group, any deterministic classifier using only that array must assign the same class. Summing the largest class count per group gives an empirical upper bound on correct assignments for this finite set. The calculation uses the true labels only after training for descriptive purposes. At 10 s, 73 test cases have feature arrays shared by multiple diameters. At most 154 of 200 labels can be recovered by a deterministic mapping of the two curves. The corresponding counts at 30, 60 and 120 s are 193, 199 and 199. These counts are specific to this representation and sample.

## File guide

- [Scenario counts](raw/scenarios.csv), [membership](raw/membership.csv) and [training exclusions](raw/excluded.csv) give row-level membership and overlapping reasons. The split field preserves the original assignment. Filter on included = 1 to reconstruct a scenario.
- [Overlap counts](raw/overlap.csv) compare segment, nominal site, group and three array representations across every partition pair. The left and right match counts concern cases, while shared_keys counts distinct common values.
- [Predictions](raw/predictions.csv) give the four outputs for each held-out case and scenario. [Run scores](scores/runs.csv), [segment scores](scores/by_segment.csv) and [confusion counts](scores/confusion.csv) preserve all seeds. [Configuration](raw/config.json) records versions, inputs, seeds and agreement with earlier predictions. Code and CSV hashes use LF line endings. The ZIP hash covers the exact bytes.
- Ten scenarios use nine distinct input and training combinations. Grouped and filtered inputs coincide at 120 s, so those predictions are reused. Two full executions on the same CPU host reproduced every raw and score file byte for byte. All 1,600 archived prediction cells in the original comparison agreed. Independent arithmetic verified 13,440 membership flags and 4,000 nearest-neighbour classifications. Small numerical differences are possible on other platforms.

