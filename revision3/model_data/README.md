# Pressure data for model development

The local offline copy includes the compressed arrays. In a repository checkout, run `python3 materialize.py` from this directory to reconstruct and verify them before reading. This step also requires SciPy.

The model archive (results/pressure.npz) holds one matrix per simulation. It covers 1,786 cases from a single gas-pipeline model. Each matrix has 39 pressure channels and 3,001 samples at 0.1 s intervals, from 0 to 300 s inclusive. Pressures are in MPa. The source archive is retained separately. This derivative standardizes decimal precision, without centering, scaling, interpolation or removal of channels. [中文使用说明](使用说明.md)

Use this derivative to test whether differences in numerical precision affect a classifier. Use the original export for primary pressure-response and threshold analyses. The 1,344 main leak cases are unchanged. The choice of version matters for some flow adjustments.

## Read a case

From this directory with Python 3.12 and NumPy, run

```sh
python3 read.py results --verify --index 0
```

The optional verification reads every matrix and checks the six files listed in [SHA256SUMS](results/SHA256SUMS). For training, open the NPZ once. Each pressure array is independently compressed. Read it by key to avoid loading the entire collection.

```python
import numpy as np
from read import labels, base_split

rows = labels("results")
indices = base_split(rows, "train")[:16]
with np.load("results/pressure.npz", allow_pickle=False) as archive:
    assert archive["case_id"][indices[0]] == rows[indices[0]]["case_id"]
    x = np.stack([archive[rows[i]["npz_key"]] for i in indices])
    t = archive["time_s"]
y_mm = np.array([int(rows[i]["leak_diameter_mm"]) for i in indices])
assert x.shape == (16, 39, 3001)
# 39.9 s is the reference. Keep observations through 100 s for a 60 s task.
window = x[:, :, (t >= 39.9) & (t <= 100.0)]
assert window.shape == (16, 39, 602)
```

This example loads a raw time window for model development. The diameter benchmark performs additional feature extraction. The helper preserves the original split order for nearest-neighbour tie breaking. For stricter partitions use the separate evaluation membership tables and join on `case_id`.

**Avoid label leakage.** The identifier, case order, array key, station codes, nominal settings, segment, flags and reference links carry information about labels or acquisition. Use them for joins, targets and audits only. Model inputs should use pressure values within the declared window. Fit any additional scaling on the training partition only. The archive order groups cases by source file path. A contiguous slice of rows is unsuitable as a hold-out set. A general five-class split is not supplied.

## File and field guide

`pressure.npz` uses only non-object NumPy arrays. The logical shape is (1,786 cases, 39 channels, 3,001 time points). Its keys are

| Key | Value |
|---|---|
| `p0000` through `p1785` | One C-order float32 pressure matrix per key. Axis 0 is channel, axis 1 is time. |
| `case_id` | Ordered Unicode case IDs, matching the rows of the label table. |
| `channel_id` | C01 to C39 in the original MAT row order. |
| `time_s` | Float64 simulation seconds. Integer index 399 is 39.9 s and index 400 is 40.0 s. |
| `shape` | Three integers giving the logical dimensions. |

[channels.csv](results/channels.csv) maps `channel_id` to `mat_row_1based`. The optional `pair_with` identifies the two pairs checked for pressure equality. Channel codes mask sensor names. The retained case and station codes preclude treating the package as fully anonymized. Channel order does not encode geographic proximity. Simulated pipeline coordinates and field geometry need separate verification.

[labels.csv](results/labels.csv) has one row per case. CSV files use UTF-8 with a BOM. Empty cells indicate an inapplicable or unobserved value.

| Fields | Definition |
|---|---|
| `index0`, `npz_key`, `case_id` | Zero-based position, array key and original unique case ID. |
| `case_type`, `is_anomaly` | Five labels. Source class 1 contains leak and valve_closure. Class 0 contains normal, flow_adjustment and pressure_adjustment. |
| `event_onset_s` | Nominal action start at 40 s. Blank for the ten steady cases. A pressure response may appear later. |
| `inlet_pressure_mpa`, `inlet_flow_10k_m3_per_day`, `inlet_conditions_source` | Nominal pressure and throughput in MPa and 10,000 m³ per day. The main leak settings come from the source description. Other settings come from filenames. |
| `event_station_code`, `target_pressure_mpa`, `station_flow_change_pct`, `valve_name` | Station identifier, pressure set point, signed percentage change in withdrawal and valve label where applicable. Set points describe commands. |
| `segment_id`, `leak_point_in_segment`, `leak_location_id` | Nominal segment, within-segment point and their combined label. P1 to P5 are categorical codes. No assumption of equal spacing is needed. |
| `leak_diameter_mm`, `leak_group` | Nominal diameter in mm. The base group contains 168 locations × 8 diameters. The supplementary group contains 12 additional operating conditions at three locations. |
| `nominal_normal_id` | Steady comparator at the same nominal inlet pressure and throughput. Each steady case points to itself. A match does not verify all simulator controls. |
| `base_split`, `split_rank_1based` | Original train, validation or test assignment and one-based row position within the entire original split table. Both are blank outside the base group. |

[quality.csv](results/quality.csv) joins on `case_id`. Boolean indicators use 1 for true and 0 for false.

| Fields | Definition |
|---|---|
| `raw_sha256`, `model_sha256` | Digest of matrix bytes in little-endian float32, C order, excluding container headers. |
| `constant`, `group_size`, `binary_conflict` | Each row constant over time, count of cases sharing the full matrix including itself, and multiple binary labels in that group. The transformation preserves all three properties. |
| `raw_pre_equal`, `model_pre_equal`, `raw_pre_gap_kpa` | Exact match over the first 400 frames with the nominal steady comparator, before and after rounding, and maximum original absolute discrepancy in kPa. |
| `changed_cells`, `changed_pre_cells`, `max_round_delta_kpa` | Count of changed entries in the entire matrix and in the first 400 frames, and maximum absolute difference in kPa. |
| `c10_c11_max_kpa`, `c10_c11_first_diff_s`, `c25_c26_max_kpa` | Original maximum absolute pairwise gaps and first time of inequality for C10/C11 in simulation seconds. Pair equality at every frame is preserved. |
| `raw_peak60_kpa`, `model_peak60_kpa` | Maximum absolute change anywhere from 40 through 100 s relative to the same channel at 39.9 s. |
| `raw_first_1kpa_delay_s`, `model_first_1kpa_delay_s` | First time any absolute change from that reference reaches at least 1 kPa, minus 40 s. Blank if never observed through 300 s. This is a signal threshold, independent of any classification task. |
| `raw_flags` | Original audit flags. Multiple flags are separated by a vertical bar. See the checks below. |

[pressure_targets.csv](results/pressure_targets.csv) covers the 20 pressure adjustments. The fields `direction` and `setpoint_mpa` describe the command. C01 pressure values at 39.9, 90 and 300 s are recorded in MPa. At 90 and 300 s, `gap` is the set point minus the observed pressure and `equal` indicates equality at four decimal places in MPa. `first_equal_s` is the first sample at or after 40 s that equals the set point at that precision, in simulation seconds. A blank denotes no such observed sample. Equality at a sample does not establish sustained control.

## Rebuild and audit

Run from this directory. DATA_PROJECT denotes the folder containing the source ZIP and metadata subdirectory. Choose a new output directory. The tested environment used Python 3.12, NumPy 2.3.5 and SciPy 1.15.3.

```sh
python3 build.py DATA_PROJECT rebuilt
python3 read.py rebuilt --verify
```

[build.py](build.py) verifies pinned SHA-256 digests for the original ZIP and three source CSVs, normalizing CRLF to LF in those CSVs before hashing. It reconstructs expected labels from the design, compares the exact paths, grid, class counts and split indices, then checks the variable name, dimensions, type, finite values and digest of every MAT matrix. It writes the NPZ and reopens every array. Conversion applies `np.round(p.astype(np.float64), 4).astype("<f4")` to MPa values. Peak and time comparisons promote the stored float32 operands to float64 before subtraction and conversion to kPa. Binary representation can shift a value near a threshold. Compare matrix-level hashes across platforms if archive compression differs.

### Reference checks

The [summary](results/summary.json) gives counts and input hashes. These checks assess exported data and label consistency. Links to specific simulation runs, pressure reference conventions and independent physical validation remain subject to engineering review.

| Check | Observation |
|---|---|
| Coverage | 1,356 leaks, 280 valve closures, 120 flow adjustments, 20 pressure adjustments and 10 steady cases. Each version contains 209,031,654 finite values. |
| Main diameter split | 944 training, 200 validation and 200 test cases. No shared nominal segment, nominal point or full matrix between these three partitions. This check excludes cropped windows, derived features and cumulative pipeline distances. |
| `same_pressure_different_labels` and `flat_event` | Both versions contain 1,784 distinct full matrices. S1/P1 at 25 and 50 mm shares one constant pressure matrix with its steady comparator. Retain all three labels and document their ambiguity. |
| `raq_pair_differs` | C10 and C11 differ at least once in 68 cases, including 11 by 100 s. C25 and C26 agree at all samples in every case. This does not establish whether either pair was exported from distinct source variables. |
| `baseline_differs` | The original first 400 frames match the nominal comparator in 1,669 of 1,776 events. The 107 discrepancies occur in flow adjustments. The maximum is 0.0495911 kPa. All 1,776 match after rounding. The four raw flags together mark 178 distinct records. |
| Precision as a class cue | Rounding changes at least one pre-event value in 107 of 120 flow adjustments and none of the other 1,666 cases. Rounding the derivative again changes no value. The check does not establish that a particular classifier used this cue. |
| Threshold sensitivity | The largest change to any individual pressure is 0.0500679 kPa. The largest absolute change in a 60 s peak is 0.09346 kPa. First crossing times change for 60 flow adjustments observed in both versions, by up to 43.2 s. One additional case crosses only in the derivative. |
| Pressure commands | All ten downward commands match C01 at 90 and 300 s. None of the ten upward commands match any observed C01 sample after onset. At 300 s the shortfall ranges from 0.3041 to 0.9401 MPa. |

