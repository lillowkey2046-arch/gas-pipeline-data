"""Read one training record. Add --predict for a 1-NN example on validation data."""

import argparse
import csv
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.io import loadmat

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = "leak_S3_P4_D50_P9.0_Q1400"


def pressure(archive, row):
    data = loadmat(BytesIO(archive.read(row["zip_path"])))
    return data[row["mat_variable"]]  # (39, 3001), MPa


def features(p):
    # 39.9 s reference, then 40.0 to 100.0 s inclusive. Sample the changes at 1 Hz.
    x = p[:, 399:1001].astype(np.float64)
    change = np.abs(x[:, 1:] - x[:, :1]) * 1000
    traces = np.stack([change.max(axis=0), change.mean(axis=0)])
    return np.log1p(traces[:, ::10]).astype(np.float32)  # (2, 61)


def main(predict=False):
    with (ROOT / "metadata/split.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    train = [row for row in rows if row["split"] == "train"]
    example = next(row for row in train if row["case_id"] == EXAMPLE)
    with ZipFile(ROOT / "管道工况数据集.zip", metadata_encoding="gb18030") as z:
        p = pressure(z, example)
        print("Training case:", example["case_id"])
        print("Pressure (MPa):", p.shape, p.dtype)
        print("Features:", features(p).shape, "Label (mm):", example["leak_diameter_mm"])
        if predict:
            from scipy.spatial.distance import cdist

            query = next(row for row in rows if row["split"] == "validation")
            x = np.stack([features(pressure(z, row)).ravel() for row in train])
            q = features(pressure(z, query)).reshape(1, -1)
            best = cdist(q, x).argmin()  # First matching training row wins a tie.
            print("Training features:", x.shape)
            print("Validation case:", query["case_id"])
            print("Predicted (mm):", train[best]["leak_diameter_mm"])
            print("Reference (mm):", query["leak_diameter_mm"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predict", action="store_true", help="Run one validation prediction")
    main(parser.parse_args().predict)
