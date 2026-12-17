# Simulated pressure time series for operating events in a long-distance natural gas pipeline

[中文](README.md) · [Event index](metadata/manifest.csv) · [Pressure channels](metadata/sensors.csv) · [Split](metadata/split.csv) · [Quality flags](metadata/flags.csv) · [Reproduction](research/README.md)

[Model-ready arrays and reproduction](revision3/README.md) · [Response tables](revision3/science/README.md) · [Segment and window comparisons](revision3/evaluation/README.md)

This collection contains 1,786 transient or steady simulations of one natural gas pipeline. Each record is a time series of pressure on 39 channels, sampled at 10 Hz for 300 s. All 168 base leak locations have a record at each of eight orifice diameters. This pairing allows comparisons of diameter at a fixed location and comparisons of location at a fixed diameter.

The five event categories have different coverage. The [inlet settings table](research/characterization/tables/coverage.csv) lists the available combinations. The data are simulated and have no independent field labels for leak transients.

| Event | Runs | Coverage |
|---|---:|---|
| Steady operation | 10 | One reference per inlet setting |
| Pressure adjustment | 20 | Two changes per setting |
| Flow adjustment | 120 | Four offtake stations and three changes per setting |
| Leak | 1,356 | 1,344 base runs and 12 additional runs under two other inlet settings |
| Valve closure | 280 | 28 valves per setting |

## Read one record

Keep the [original ZIP](管道工况数据集.zip?raw=true) in the repository root. Use Python 3.12. The CSV tables use UTF-8 with a byte order mark. Select entries by the manifest to preserve the original Chinese paths.

```sh
python3 release/verify.py
python3 -m pip install numpy==2.3.5 scipy==1.15.3
python3 examples/quickstart.py
python3 examples/quickstart.py --predict
```

```python
import csv
from io import BytesIO
from zipfile import ZipFile

from scipy.io import loadmat

with open("metadata/manifest.csv", encoding="utf-8-sig", newline="") as f:
    row = next(r for r in csv.DictReader(f) if r["case_id"] == "leak_S3_P4_D50_P9.0_Q1400")
with ZipFile("管道工况数据集.zip", metadata_encoding="gb18030") as z:
    pressure = loadmat(BytesIO(z.read(row["zip_path"])))[row["mat_variable"]]
assert pressure.shape == (39, 3001) and pressure.dtype.name == "float32"
# Pressure at row 5, 40.0 s, in MPa. Python indices start at zero.
print(pressure[4, 400])
```

## What the records represent

The simulation team reports PipelineStudio 4.2.1.0, 34 segments, an internal diameter of 1,016 mm, a solver step of 0.05 s and a total simulation time of 2,700 s. The archive contains only the 0–300 s exports. Events are scheduled at 40 s. Sensor response may be delayed. The base leaks use a reported inlet condition of 9.0 MPa and 14 million m³/day. Segment and point indices identify locations. S15 and S18 contain P2–P5 only, the other segments P1–P5. The reported length of 781.7 km differs from the sum of pipe lengths in the supplied template. Treat P1–P5 as nominal indices. The geometry of the actual runs remains unconfirmed.

The reported engineering setup, export properties and checks on earlier steady-state evidence are documented [separately](docs/validation.md). The simulator project, full control history, solver logs and original field measurements are outside the archive. Reproducible processing begins with the exported matrices. One of six earlier steady-state comparisons shares the inlet setting of an archived record. Four of seven valves with matching names differ beyond rounding tolerance between the earlier simulation table and the export. The earlier percentage errors cannot be assigned to this release.

## Manifest dictionary

[manifest.csv](metadata/manifest.csv) contains one row per simulation. Blank cells indicate an inapplicable or unavailable value. Boolean flags use 0 and 1. Do not pass labels, file paths, identifiers, fold names, quality flags or future measurements to a learner.

| Field | Meaning |
|---|---|
| `case_id`, `zip_path`, `mat_variable` | Unique record key, original path, MATLAB variable. These include label information. |
| `case_type`, `case_type_zh`, `is_anomaly` | English and Chinese event labels from the archive, with 1 for a leak or valve closure and 0 for other operations. |
| `event_onset_s` | Scheduled event time in seconds. Empty for steady operation. |
| `inlet_pressure_mpa`, `inlet_flow_10k_m3_per_day`, `inlet_conditions_source` | Initial pressure (MPa), flow (10⁴ m³/day), and source. Base leak settings come from the original description, other settings from paths. |
| `event_station_code`, `target_pressure_mpa`, `station_flow_change_pct`, `valve_name` | Station, pressure target, signed flow adjustment in percent, or closure site, where applicable. |
| `segment_id`, `leak_point_in_segment`, `leak_location_id` | Segment identifier, within-segment label and composite location. |
| `leak_group`, `leak_diameter_mm`, `segment_fold` | Base or supplementary, nominal diameter in mm, and segment assignment. Use [split.csv](metadata/split.csv) to select the 1,344 scored cases. |
| `sensor_count`, `sample_count`, `sample_interval_s` | Number of rows, samples per row and spacing in seconds. |
| `pressure_unit`, `pressure_dtype`, `pressure_sha256` | MPa, float32, and SHA-256 of little-endian float32 matrix bytes in row-major order. |
| `nominal_normal_id`, `matched_normal_case_id` | Steady record at the same nominal inlet setting, and its ID only if every pre-event value also agrees. A steady record references itself. |
| `pre40_equals_normal`, `pre40_max_gap_kpa` | Equality over 0–39.9 s and largest difference in magnitude from the nominal reference in kPa. |
| `peak20_kpa`, `peak60_kpa`, `peak260_kpa` | Maximum absolute change from each channel's own 39.9 s value over all channels and 10 Hz samples from 40 s to 60, 100 or 300 s inclusive. |
| `first_1kpa_delay_s` | Earliest time after onset at which any channel changes by at least 1 kPa. Blank if never reached or steady. |
| `is_pressure_constant_over_time` | Every channel stays at its own initial pressure. |
| `pressure_duplicate_group_id`, `pressure_duplicate_group_size`, `pressure_duplicate_group_label_conflict` | Exact complete-matrix group, number of members, and whether binary labels conflict. Empty for unique matrices. |
| `raq_max_gap_kpa`, `bwl_max_gap_kpa` | Largest absolute difference over time for rows 10/11 and 25/26 respectively, in kPa. |
| `quality_flags` | Pipe-separated observations. A blank means that none of the defined checks fired. |

The [channel table](metadata/sensors.csv) gives one-based matrix positions, node IDs, source labels, Chinese facility types and names, and paired rows with difference counts where relevant. Some facilities have multiple channels. [Reference examples](metadata/sensor_examples.csv) support the adopted row order. The [schematic](docs/network.svg) is partial.

## Known limitations

All 178 flagged records remain in the archive. Across the 1,786 records there are 1,784 distinct complete pressure matrices. The 25 and 50 mm leaks at S1/P1 and one steady run are identical (`same_pressure_different_labels`). Both leaks are constant (`flat_event`) and both count in the test. Rows 10 and 11 differ in 68 records (`raq_pair_differs`), rows 25 and 26 coincide throughout. Before 40 s, 107 flow adjustments differ slightly from the nominal reference (`baseline_differs`). Flag counts overlap.

Among ten inlet settings, only three include leaks. A classifier could exploit this imbalance. Within the base setting, all 1,387 records share identical pre-event pressures. Only one steady reference is available at that setting. The [matched examples](research/characterization/README.md) are descriptive and give no false-alarm rate.

## Leak location and observation time

At each of the 168 sites, the 100 mm leak produced a larger peak than the 50 mm leak during the first 60 s. Across sites, the ordering can change with the observation window. The example below uses the sites with the largest and smallest 60 s differences between the two diameters. [All four records](revision3/science/paired/examples.csv)

| Site | Diameter | First change ≥ 1 kPa | Peak at 60 s | Peak at 120 s |
| --- | ---: | ---: | ---: | ---: |
| S34/P5 | 50 mm | 14.3 s | 15.90 kPa | 21.80 kPa |
| S4/P3 | 100 mm | 61.4 s | 0.60 kPa | 28.40 kPa |

Each peak is the maximum absolute pressure change across all channels and samples from the 40 s onset to the cutoff, relative to 39.9 s. Across seven adjacent diameter pairs and distinct sites, the smaller opening produced the higher peak in 39,523 of 196,392 comparisons at 60 s (20.1%) and 9,389 at 120 s (4.8%). The windows use the same pairs. A run contributes to multiple comparisons.

[Diameter pairs](revision3/science/paired/pairs.csv) · [Six windows](revision3/science/paired/windows.csv) · [Changes in ordering](revision3/science/paired/transitions.csv) · [Methods and fields](revision3/science/paired/README.md)

## Diameter classification on held-out segments

For a known leak beginning at 40 s, classify its diameter as 25, 50, 100, 150, 200, 300, 400 or 600 mm. Split by segment before deriving windows. Training uses 944 cases from 24 segments. Validation (S6, S8, S19, S23, S29) and test (S1, S10, S16, S27, S33) each contain 200 cases from five other segments. The same test segments were previously used in forecasting work. This is a within-pipeline benchmark with a known onset.

The peak baseline uses the full 10 Hz window. The other methods use two 61-point sequences. At each whole second from 40 to 100 s, take the maximum and mean across channels of absolute pressure changes from 39.9 s in kPa, then apply `log1p`. The [full results](results/fixed/summary.csv) cover all five baselines. In the full test, 1-NN correctly classified 190/200 records. GRU accuracy averaged 92.8% across three seeds. The [individual predictions](results/fixed/predictions.csv), [validation stress tests](research/sensitivity/README.md) and [reproduction commands](research/README.md) accompany the scores.

The [grouped comparison](revision3/evaluation/README.md) keeps 792 training cases and the same 200 test cases. [Results by window and channel set](revision3/evaluation/scores/summary.csv)

## Reproduction

For the four paired-peak tables, use the NumPy and SciPy versions above. Run from the repository root with a new output directory.

```sh
python3 revision3/science/paired_peaks.py . new_pairs
```

For the full analysis, the first script verifies 41 archived files and reproduces the original benchmark. The second rebuilds the model arrays, paired comparisons and supplementary evaluations, checking 36 output files.

```sh
python3 -m pip install -r requirements.txt
python3 research/check_all.py new_original
python3 revision3/replay.py new_revision3
```

## Version and citation

Public release candidate `v0.2.0-rc1`. Please record the code commit and the [source archive checksum](metadata/audit.json). The project has no assigned DOI or declared open licence for the data or code. [Version and citation](release/README.md)
