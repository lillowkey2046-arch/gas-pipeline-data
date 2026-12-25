# GasPipeSim

**Simulated operating events in natural gas pipelines**　[中文](README.md)

GasPipeSim contains **4,175 multichannel pressure records** from four groups of gas pipeline simulations. The records cover leaks, pressure and flow adjustments, valve closures and steady operation. Each spans 300 s with 3,001 samples per channel. The groups have different channel counts. The four-diameter subset supports comparisons across held-out locations, pipe segments and simulation groups.

[Record index](gaspipesim/records.csv) · [Four-class data](gaspipesim/common4.npz?raw=true) · [Splits](gaspipesim/common4.csv) · [Data dictionary](gaspipesim/README.en.md) · [Citation](release/README.md)

## Pressure data

Each NPZ file can be used on its own. G1–G4 designate simulation groups. The engineering models have not been established as four independent networks.

| Download | Channels | Leaks | Pressure adjustments | Flow adjustments | Closures | Steady | Records |
|:--|--:|--:|--:|--:|--:|--:|--:|
| [G1](gaspipesim/pressure/G1.npz?raw=true) | 39 | 1,356 | 20 | 120 | 280 | 10 | 1,786 |
| [G2](gaspipesim/pressure/G2.npz?raw=true) | 61 | 780 | 18 | 108 | 243 | 9 | 1,158 |
| [G3](gaspipesim/pressure/G3.npz?raw=true) | 24 | 325 | 18 | 81 | 72 | 9 | 505 |
| [G4](gaspipesim/pressure/G4.npz?raw=true) | 33 | 465 | 18 | 108 | 126 | 9 | 726 |
| **Total** | | **2,926** | **74** | **417** | **721** | **37** | **4,175** |

Download G2.npz and run this example in the same directory.

```python
import numpy as np

with np.load("G2.npz", allow_pickle=False) as group:
    pressure = group["G2_0001"]
    print(pressure.shape, pressure.dtype)  # (61, 3001) float32
```

Rows are pressure channels and columns are sampling times. The files retain the exported numerical values and channel order. G1 contains gauge pressure in MPa. The pressure unit, pressure reference and channel mapping for G2–G4 await confirmation. Channel numbers need not correspond across groups.

## Leak diameter classification

Each group includes leaks of 25, 50, 100 and 150 mm. Within each group, locations with identical pressure matrices at all four diameters contribute one set of four records. The subset contains **1,936 of the 4,175 records**, with 484 per diameter. Given a scheduled onset at 40 s, the task is to identify the target diameter from the next 60 s of pressure changes.

Only [common4.npz](gaspipesim/common4.npz?raw=true) is needed for this example. It holds out G3 and uses the other three groups for training.

```python
import numpy as np

with np.load("common4.npz", allow_pickle=False) as data:
    X = data["X"]
    y = data["diameter_mm"]
    test = data["domain"] == "G3"
    X_train, y_train = X[~test], y[~test]
    X_test, y_test = X[test], y[test]
    print(X_train.shape, X_test.shape)  # (1684, 2, 61) (252, 2, 61)
```

The two traces summarize the maximum and mean absolute pressure change across channels. The subset retains the labels of 19 records with no observable change in the first minute. For position or segment holdouts, use the [split function](gaspipesim/__init__.py) to keep matching inputs together. See the [protocol](gaspipesim/README.en.md) for all-zero matches across groups.

## Versions and verification

From the repository root, run `python3 -m gaspipesim.verify` with Python 3.11 or later and NumPy. This checks the [file digests](gaspipesim/SHA256SUMS), reads each pressure matrix, reconstructs the features and checks the splits.

The [single-pipeline edition v0.2.0-rc1](README.single.en.md) retains the MAT archive, eight-diameter task and previous benchmarks. The 1,344 base leak matrices in G1 match that edition. The numerical values differ for 26 flow adjustment records. Cite the edition used and avoid adding the two record counts. All data are simulated. No field measurements are included.
