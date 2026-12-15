# Pressure response and benchmark errors

This analysis describes the exported simulations after the fixed benchmark was scored. It uses test labels for diagnosis. The original split, predictions and all 200 test records are retained. The summaries give counts for this set of simulations. Cases at the same location and pairs sharing a record are dependent.

## Reproduce the tables

From the repository root, use Python 3.12 with the original ZIP, [metadata](../../metadata/) and [benchmark results](../../results/) in place. Choose a new or empty output directory.

```sh
python3 -m pip install numpy==2.3.5 scipy==1.15.3
python3 research/characterization/analyze.py reproduced_characterization
diff -r research/characterization/tables reproduced_characterization
```

[The script](analyze.py) checks the archive version and frozen index hashes. It reads the 1,356 leak and 12 main-condition flow adjustment matrices, checks their hashes, and compares each pre-event profile to its corresponding normal run. All 1,368 match over 0–39.9 s. This check covers just the selected records. See the [full audit](../../metadata/audit.json) for other event types.

## Coverage of inlet settings

[Coverage](tables/coverage.csv) counts all 1,786 records by nominal initial pressure and flow. Flow units are 10⁴ m³/day. Each of the ten settings has one normal run, two pressure adjustments, twelve flow adjustments and 28 valve closures. The leak counts are subtotals of the base and supplementary columns.

- The 1,344 base leaks share one inlet setting of 9.0 MPa and 1,400 flow units. They cover 168 locations on 34 segments, with one run at each of eight orifice diameters per location.
- Two other settings, 8.4 and 9.5 MPa at 1,119 flow units, have six leaks each. The remaining seven have none.

Consequently, a classifier trained across all five categories could use the inlet setting as a shortcut. The diameter benchmark uses only the base leaks.

## Does a larger orifice produce a larger peak?

We subtract each channel's pressure at 39.9 s from its own samples, converting to float64 before subtraction. The peak is the largest absolute change in kPa across 39 channels and all 10 Hz samples from the scheduled event at 40 s through the specified end time, inclusive. Elapsed times use 40 s as zero. The 1 kPa crossing is the first sample at which any channel changes by at least 1 kPa in magnitude. It serves as a descriptive reference without field calibration.

[Within-location ordering](tables/peak_order.csv) compares consecutive diameters in ascending order at each base location. Comparisons use unrounded values. A location with both a tie and a decrease counts under decreases.

| Seconds after onset | All seven steps increase | Ties without decreases | At least one decrease |
| ---: | ---: | ---: | ---: |
| 20 | 88 | 80 | 0 |
| 60 | 167 | 1 | 0 |
| 260 | 166 | 0 | 2 |

[All ties and decreases](tables/peak_exceptions.csv) are listed by adjacent diameter pair. At 60 s, S1/P1 has equal peaks for 25 and 50 mm (zero), and for 400 and 600 mm (about 1,200 kPa). At 260 s, the change from 300 to 400 mm lowers the observed peak by about 0.20 kPa at S1/P1 and 0.10 kPa at S1/P2. The data do not establish a physical cause for these small differences.

Across locations, the 60 s peak ranges overlap for every pair of adjacent diameters. For example, the 50 mm peak at S34/P5 reaches 15.90 kPa, while the 100 mm peak at S4/P3 reaches 0.60 kPa. A single increasing sequence of peak thresholds cannot recover all labels. [Peak summaries](tables/peak_summary.csv) include the range and linearly interpolated quartiles across 168 locations for each diameter and window.

## Six matched comparisons across settings

[The 18 records](tables/cross_condition.csv) pair each of the six location–diameter combinations (S3/P3, S16/P3 and S30/P3 at 25 and 100 mm) across all three leak settings. The table gives 60 s and 260 s peaks and the first 1 kPa crossing over 260 s.

At flow 1,119, the 260 s peak at 9.5 MPa exceeds the corresponding 8.4 MPa peak in all six comparisons. The differences span 0.20–0.30 kPa for 25 mm and 4.30–5.20 kPa for 100 mm. The 1 kPa crossing occurs earlier in five comparisons and at the same time in one. All nine 25 mm runs take longer than 60 s to reach 1 kPa.

Comparisons with the 9.0 MPa base run change both pressure and flow. These six matched groups have no within-setting replication and offer limited evidence about other locations or diameters. They do not establish transfer across operating conditions.

## Flow adjustments and leaks with equal peaks

We reconstruct every exact 60 s peak match between the 12 flow adjustments and 1,344 leaks at the base setting, checking against the [original table including unmatched controls](../../results/peak_pairs.csv). The [44 matched pairs](tables/peak_pairs.csv) reuse ten distinct adjustments and 36 distinct leaks. Direction denotes the sign of the pressure change at the absolute peak. Peak time is its first occurrence anywhere in the 39 channels. The peak channels may differ between runs.

- The adjustment peaks upward and the leak downward in 25 pairs. Both peak downward in 19. Of those 19, the leak reaches its peak later in 18.
- One pair shares the same peak magnitude, direction and first peak time. The NK 20% increase and the S9/P1 50 mm leak both peak downward at 59.8 s. They cross 1 kPa at 7.5 and 18.1 s, respectively.
- In all 17 pairs reaching 1 kPa within 60 s, the leak reaches it later. The median paired delay difference is 10.3 s, with a range of 7.6–27.0 s. Delay fields are empty for the 27 pairs below 1 kPa.

These comparisons condition on equal peaks and known onset times. They describe differences in waveform timing and sign. They cannot estimate sensitivity, false alarms or performance on continuous monitoring streams.

## Where the nearest-neighbor baseline fails

We reuse the [benchmark features](../../benchmark/run.py) for a known leak onset. At each whole second from 0 to 60 s inclusive, take the maximum and mean absolute changes across channels in kPa. Apply `log1p` and use squared Euclidean distance on the resulting 122 values, taking the first training row in split order for distance ties. [Segment counts](tables/segment_errors.csv) include segments without errors. [Incorrect predictions](tables/mistakes.csv) give the nearest reference run and signed steps in the ordered diameter classes. The class spacing in mm varies. An exact feature match indicates zero distance in this representation.

| Evaluation | Correct | Too small | Too large | One step off | Two or more steps off |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fixed test, 5 segments | 190/200 | 2 | 8 | 6 | 4 |
| Training only, 24 held-out segments in turn | 891/944 | 22 | 31 | 52 | 1 |

All [fixed test predictions](../../results/fixed/predictions.csv) for 1-NN reproduce individually. S1 contributes all ten errors, seven at P1 and three at P2. All four larger misses overestimate by two classes. Just one of the eleven test runs with a 60 s peak below 1 kPa is wrong. The 25 and 50 mm runs at S1/P1 have identical constant pressures and different labels. The baseline assigns both to 25 mm. Three test inputs also match training inputs in the benchmark window, as documented in the [overlap audit](../../results/fixed/input_overlap.csv).

Each [training-only fold](../../results/development/train_loso.csv) compares one segment to the remaining 23 training segments. All 24 correct counts reproduce. S34 accounts for 20 of the 53 errors, each one class too high. S5 and S26 contribute eight errors each. The two evaluations use different reference sets and must be reported separately. These post hoc patterns describe a particular baseline on one simulated pipeline. Any changes motivated by the test errors require fresh evaluation.
