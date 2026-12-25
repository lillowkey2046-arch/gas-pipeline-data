# GasPipeSim data dictionary and splits

[Overview](../README.en.md) · [中文](README.md) · [All records](records.csv) · [Four-class subset](common4.csv)

## Reading pressure records

Run the example from the repository root. Alternatively, download one pressure archive and use NumPy to look up a record by ID. Each NPZ stores one losslessly compressed NPY array per record. It uses ZIP compression with LZMA and requires the standard Python `lzma` module.

```python
import gaspipesim as gps

row = next(r for r in gps.records() if r["event"] == "leak" and r["domain"] == "G4")
p = gps.pressure(row["record_id"])
print(row["diameter_mm"], p.shape)  # mm, (33, 3001)
```

[records.csv](records.csv) uses UTF-8. Blank fields are unavailable or inapplicable. There are 4,175 exported records and 4,092 distinct pressure matrices. Identical matrices can have different labels. The record count does not establish the number of independent simulation runs.

| Field | Definition |
|---|---|
| `record_id` | Reassigned identifier prefixed by the group code. This is the key in the group's NPZ archive. |
| `domain` | G1 to G4 identify simulation groups. The codes do not encode geography or pressure level. |
| `event` | `leak`, `pressure` adjustment, `flow` adjustment, valve `closure` or `steady` operation. |
| `leak_set`, `diameter_mm` | 2,914 base leak records and 12 additional records in G1, coded as `base` and `extra`. Diameter is the target value in mm from the source label. |
| `segment_id`, `site_id` | Coded segment and location keys. A site key represents a segment and point label. It does not establish distance or a unique physical node. |
| `response_id` | Locations in the same group with four identical matching base matrices share this ID. Other diameters at those locations inherit the ID. |
| `channels`, `samples` | Rows and columns. Column j represents simulation time j / 10 seconds using zero-based indexing. |
| `flat`, `negative`, `step_gt_10` | All channels constant in time, any negative reading, or any absolute one-step change greater than 10 in stored units. A value of 1 indicates a match. |
| `common4` | 1 for records included in the subset. Join on record_id. |
| `matrix_sha256` | SHA-256 over little-endian float32 values in C order without the NPY header. |

The new archives omit source paths, engineering project names, station and valve names, original variable names and export timestamps. The crosswalk is excluded. Matching numerical values may still link records to previous data. The [G1 specifications](../docs/validation.md) do not establish the engineering settings for the other groups.

## Four diameters

The four target diameters give 1,992 records at 498 base location keys. Within a group, two locations are combined only if the full pressure matrices agree at each of 25, 50, 100 and 150 mm. One location represents each set. The 12 additional leaks are excluded from this subset. All records remain in the pressure archives.

| Group | Location keys | Distinct sets of four | Records | Zero change in first minute |
|---|---:|---:|---:|---:|
| G1 | 168 | 168 | 672 | 4 |
| G2 | 170 | 163 | 652 | 7 |
| G3 | 65 | 63 | 252 | 4 |
| G4 | 95 | 90 | 360 | 4 |
| Total | 498 | 484 | 1,936 | 19 |

The zero-based `row` in [common4.csv](common4.csv) indexes [common4.npz](common4.npz?raw=true). For each record, subtract column 399 (39.9 s) from columns 400 to 1000 at a stride of 10, including 40 and 100 s. Multiply the absolute differences by 1,000. Take the maximum and the mean across channels at each time, then apply `log1p`. The resulting float32 array `X` has shape `(1936, 2, 61)`. The factor of 1,000 preserves the benchmark convention and does not establish common physical units.

Use only `X` to predict `diameter_mm`. Exclude the row order, IDs, group, locations, split fields and quality indicators from the predictors. The 19 records flagged by `zero_60` have two all-zero change traces. Pressure was constant throughout 17 records and changed after 100 s in the other two. Negative and step flags cover the full 300 s. Their causes remain unresolved.

## Evaluation

```python
import gaspipesim as gps

data = gps.common4()
train, test = gps.split(data, "G3", "position", 1)
assert not set(data["component"][train]) & set(data["component"][test])
train, test = gps.split(data, "G3", "segment", 1)
train, test = gps.split(data, "G3", "domain")
print(len(train), len(test))  # 1684 252
```

- **Position folds** (`position_fold`). Within each group, records are linked by a shared response set, verified equal chainage, an identical full matrix or raw window (columns 399–1000), or identical baseline or initial-pressure-adjusted inputs. The adjusted input additionally multiplies the changes by the mean baseline pressure across channels raised to the power 2/3 before aggregation. Only G1 has verified chainage groups, with 168 keys at 137 chainages. The connected components (`component`) number 134, 143, 57 and 75 in G1–G4. Hold out folds 1 to 5 in turn within each group.
- **Segment folds** (`segment_fold`). All segment aliases of a shared response set stay together. Use `split` to exclude training records that share a component with the test fold. Taking the complement of the fold alone skips this exclusion.
- **Group holdout** (`domain`). Train on the other three groups. No exact raw pressure windows match across groups. Across the four rotations, 19 test records have all-zero inputs that also occur in training. These records and their labels remain in the data.

Each protocol tests each of the 1,936 records once. Use grouped validation within the training partition for model selection. Report the individual group scores and their unweighted mean. The task assumes a known leak onset and provides no evidence of field detection performance.

Run `python3 -m gaspipesim.verify` to check the seven [data files](SHA256SUMS), individual pressure matrices, features and splits.
