# Computational reproduction of the pipeline benchmark

**15 December 2026 · Candidate v0.2.0-rc1 · 0bcf8a2**

All four regenerated metadata files and 22 regenerated result files matched the candidate byte for byte. A separate calculation from the exported pressure matrices reproduced both deterministic baselines on all 400 validation and test cases. Recalculation from the individual predictions confirmed the test scores of all five methods.

This was an internal check in separate processes on the same host, using a fresh virtual environment. The only project input was the archived candidate. The check starts with the exported matrices. It leaves simulation fidelity, transfer to other pipelines, field performance and reproducibility on other platforms untested. The original protocol records earlier forecasting work on the same five test segments.

## Inputs and environment

| Object | SHA-256 |
|---|---|
| `pipeline-v0.2.0-rc1-0bcf8a2.zip` | `6c8960ffbf13cf56f6482512da5f514ef11321008c2961e0368e762fd96eeb7a` |
| `管道工况数据集.zip` | `fbdf2d8b588c1899f65f2f56e547b11eb6b94459ace861f6bafece41c83e1b73` |
| `metadata/split.csv`, as distributed | `9728b4c59ff9e005b665f3112187a2fd47a413fea92f2d80b9ef45ac0d2b4ffe` |
| Same split, normalized to LF with the UTF-8 BOM retained | `54cd4372c2b6a65d5f74b0d3090aa00f8ee2fd63dcf99baf8662682af3dce9ef` |

The host ran macOS 26.6.2 (25G83), Apple M5, arm64. Training used a single CPU thread. CPython 3.12.16 and pip 26.3 installed all three pinned packages from the supplied requirements, using cached wheels where available. System and user site packages were excluded. No substitutes were needed. The dependency check passed.

| Packages | Observed versions |
|---|---|
| Direct | NumPy 2.3.5, SciPy 1.15.3, PyTorch 2.7.1 |
| Additional | filelock 4.6.1, fsspec 2026.9.0, Jinja2 3.1.6, MarkupSafe 3.0.4, mpmath 1.3.0, networkx 3.7, setuptools 84.2.1, sympy 1.14.0, typing_extensions 4.16.0 |

## Repeat the check

Start in a clean directory with the candidate ZIP and the accompanying [audit_predictions.py](audit_predictions.py) side by side. Use Python 3.12. The following commands use a POSIX shell and a new output directory. The first checksum should match the archive digest above.

```sh
set -e
unset PYTHONPATH PYTHONHOME
export PYTHONNOUSERSITE=1
name=pipeline-v0.2.0-rc1-0bcf8a2
shasum -a 256 "$name.zip"
python3.12 -m zipfile -e "$name.zip" .
python3.12 -m venv .venv
. .venv/bin/activate
cd "$name"
python3 release/verify.py
python3 -m pip --disable-pip-version-check install -r requirements.txt
python3 -m pip check
python3 -m pip list --format=freeze
python3 examples/quickstart.py
python3 examples/quickstart.py --predict
python3 benchmark/test_protocol.py
python3 benchmark/reproduce.py reproduced
python3 ../audit_predictions.py .
python3 ../audit_predictions.py . --tables reproduced
```

| Step | Observed outcome | Elapsed s |
|---|---|---:|
| Checksum verifier | All 31 entries passed | 0.02 |
| Dependency installation | All requested pins installed | 49.31 |
| First read | 39 × 3,001 float32 pressures in MPa, 2 × 61 features, 50 mm label | 21.62 |
| Prediction example | 944 × 122 training array, validation case S6/P1 predicted 25 mm, reference 25 mm | 4.72 |
| Protocol tests | 6 passed | 0.16 |
| Regeneration and built-in checks | All 26 regenerated files matched | 47.50 |
| Separate audit of supplied tables | Passed | 1.16 |
| Separate audit of regenerated tables and byte comparison | Passed | 1.09 |

Elapsed times refer to one invocation per step, including interpreter startup. They are specific to this host and cache state. The two sensor reference tables in `metadata` passed the checksum verifier and are supplied as inputs. Regeneration does not recreate them.

## Independent calculations

The audit script imports no benchmark modules. It joins `metadata/split.csv` to `results/fixed/predictions.csv` by case ID, checks diameter labels against filenames and reads the 1,344 selected matrices from the original ZIP. It verifies finite float32 arrays with 39 rows and 3,001 samples. The split contains 944 training, 200 validation and 200 test cases. Each of 168 locations has one case per diameter. No location, segment or complete matrix crosses partitions. The 1,343 distinct complete matrices include one repeated matrix within the test partition.

With event onset given at 40 s, the script reconstructs absolute changes from 39.9 s through a window ending at 100 s. It fits class medians of maximum change and computes Euclidean nearest neighbours on the two log-transformed traces using only training cases. Both methods reproduce every held-out prediction. Neural network predictions come from the package rerun. The audit checks the resulting confusion matrices and segment scores separately for validation and test. It also checks accuracy, eight-class macro F1 and sample standard deviations against the summary tables to an absolute tolerance of 10⁻¹².

| Method | Accuracy, % (200) | Macro F1 (200) | Macro F1 (198) | Macro F1 (197) |
|---|---:|---:|---:|---:|
| Peak | 56.00 | 0.5433 | 0.5463 | 0.5456 |
| 1-NN | 95.00 | 0.9503 | 0.9553 | 0.9553 |
| 1D CNN | 81.00 ± 7.00 | 0.8069 ± 0.0731 | 0.8113 | 0.8127 |
| LSTM | 91.17 ± 2.02 | 0.9116 ± 0.0214 | 0.9160 | 0.9156 |
| GRU | 92.83 ± 1.04 | 0.9285 ± 0.0104 | 0.9327 | 0.9323 |

The primary analysis includes all 200 test cases. The planned 198-case check excludes two constant pressure records at S1/P1 with different labels (25 and 50 mm). The post hoc 197-case check excludes all three test windows matching a training window, including those two cases and S1/P2 at 25 mm. All three have zero change in the observation window. The neural network entries are means across seeds 11, 23 and 47. The sample standard deviations describe variation across seeds only.

### Test errors per segment

Each segment contributed 40 cases. A triplet lists errors for seeds 11, 23 and 47 in that order.

| Method | S1 | S10 | S16 | S27 | S33 |
|---|---:|---:|---:|---:|---:|
| Peak | 22 | 25 | 18 | 12 | 11 |
| 1-NN | 10 | 0 | 0 | 0 | 0 |
| 1D CNN | 15 / 17 / 12 | 12 / 16 / 8 | 6 / 6 / 0 | 5 / 6 / 0 | 6 / 3 / 2 |
| LSTM | 12 / 13 / 12 | 1 / 4 / 1 | 1 / 4 / 0 | 0 / 1 / 0 | 0 / 0 / 4 |
| GRU | 11 / 11 / 12 | 0 / 3 / 2 | 0 / 2 / 1 | 0 / 0 / 0 | 1 / 0 / 0 |

All ten 1-NN errors occurred on S1. Its 95% overall accuracy combines 75% on S1 and 100% on each of the other four segments. This concentration limits any claim of uniform performance across segments.
