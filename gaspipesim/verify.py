"""Run from the repository root with python3 -m gaspipesim.verify."""
import csv
import hashlib
import re
from collections import Counter

import numpy as np

from . import DOMAINS, ROOT, common4, features, records, split


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify_files():
    names = set()
    for line in (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        path = (ROOT / name).resolve()
        require(path.is_relative_to(ROOT) and name not in names, name)
        with path.open("rb") as stream:
            require(hashlib.file_digest(stream, "sha256").hexdigest() == digest, name)
        names.add(name)
    expected = {"records.csv", "common4.csv", "common4.npz"}
    expected.update(f"pressure/{d}.npz" for d in DOMAINS)
    require(expected <= names, "Incomplete checksum list")


def verify_labels(data):
    with (ROOT / "common4.csv").open(encoding="utf-8", newline="") as stream:
        labels = list(csv.DictReader(stream))
    require(len(labels) == len(set(data["record_id"])) == 1936, "Subset size")
    require(data["X"].shape == (1936, 2, 61), "Feature dimensions")
    for i, label in enumerate(labels):
        require(i == int(label["row"]), "Feature row order")
        for key in ("record_id", "domain", "component"):
            require(data[key][i] == label[key], key)
        for key in ("diameter_mm", "position_fold", "segment_fold", "zero_60"):
            require(data[key][i] == int(label[key]), key)
    require(Counter(data["diameter_mm"].tolist()) == dict.fromkeys((25, 50, 100, 150), 484),
            "Class counts")
    require(np.array_equal(data["zero_60"], (data["X"] == 0).all(axis=(1, 2))), "Zero flags")
    require(data["zero_60"].sum() == 19, "Zero count")
    return {label["record_id"]: label for label in labels}


def verify_pressure(data, labels):
    index = records()
    require(len(index) == len({r["record_id"] for r in index}) == 4175, "Record IDs")
    require({r["record_id"] for r in index if r["common4"] == "1"} == labels.keys(), "Subset IDs")
    require(Counter(r["event"] for r in index) ==
            dict(leak=2926, steady=37, pressure=74, flow=417, closure=721), "Event counts")
    require(len({r["matrix_sha256"] for r in index}) == 4092, "Distinct matrices")
    for group, count, channels in zip(DOMAINS, (1786, 1158, 505, 726), (39, 61, 24, 33)):
        rows = [r for r in index if r["domain"] == group]
        require(len(rows) == count, group)
        with np.load(ROOT / "pressure" / f"{group}.npz", allow_pickle=False) as src:
            require(src.files == [r["record_id"] for r in rows], group)
            for r in rows:
                key = r["record_id"]
                require(re.fullmatch(group + r"_[0-9]{4}", key), key)
                p = src[key]
                require(p.dtype == "<f4" and np.isfinite(p).all(), key)
                require(p.shape == (channels, 3001) == (int(r["channels"]), int(r["samples"])), key)
                require(hashlib.sha256(p.tobytes()).hexdigest() == r["matrix_sha256"], key)
                require(int(r["negative"]) == (p.min() < 0), key)
                require(int(r["flat"]) == (p == p[:, :1]).all(), key)
                require(int(r["step_gt_10"]) == (np.abs(np.diff(p.astype(float))).max() > 10), key)
                if key in labels:
                    lab = labels[key]
                    require(all(lab[k] == r[k] for k in ("domain", "diameter_mm", "response_id")), key)
                    require(r["event"] == "leak" and r["leak_set"] == "base", key)
                    np.testing.assert_allclose(features(p), data["X"][int(lab["row"])],
                                               atol=1e-7, rtol=1e-6, err_msg=key)
        print(group, count, "pressure records verified")


def verify_splits(data):
    signatures = [row.tobytes() for row in data["X"]]
    for method in ("domain", "position", "segment"):
        seen = np.zeros(len(signatures), dtype=int)
        matches = 0
        for group in DOMAINS:
            for fold in ([None] if method == "domain" else range(1, 6)):
                train, test = split(data, group, method, fold)
                require(len(train) and len(test) and not np.intersect1d(train, test).size, method)
                require(not np.intersect1d(data["component"][train], data["component"][test]).size,
                        "Shared component")
                seen[test] += 1
                bank = {signatures[i] for i in train}
                exact = [i for i in test if signatures[i] in bank]
                require(all(data["zero_60"][exact]), "Unexpected nonzero match")
                matches += len(exact)
        require((seen == 1).all(), method)
        require(matches == (19 if method == "domain" else 0), method)
        print(method, len(seen), "test rows,", matches, "exact feature matches")


if __name__ == "__main__":
    verify_files()
    subset = common4()
    verify_pressure(subset, verify_labels(subset))
    verify_splits(subset)
    print("GasPipeSim checks passed.")

