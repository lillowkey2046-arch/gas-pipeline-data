"""Re-score held-out predictions and recalculate two baselines from the raw export."""
import argparse
import csv
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.io import loadmat

D = np.array([25, 50, 100, 150, 200, 300, 400, 600])
SEGMENTS = ["S1", "S10", "S16", "S27", "S33"]
MODELS = ("Peak", "1NN", "CNN", "LSTM", "GRU")


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def confusion(truth, labels):
    table = np.zeros((8, 8), dtype=int)
    np.add.at(table, (np.searchsorted(D, truth), np.searchsorted(D, labels)), 1)
    return table


def macro_f1(table):
    return (2 * table.diagonal() / (table.sum(axis=0) + table.sum(axis=1))).mean()


def audit(package, tables):
    rows = read(tables / "metadata/split.csv")
    folder = tables / "results/fixed"
    scores = read(folder / "summary.csv") + read(tables / "results/posthoc_summary.csv")
    by_segment = read(folder / "by_segment.csv")
    counts = read(folder / "confusion.csv")
    parts = np.array([r["split"] for r in rows])
    y = np.array([int(r["leak_diameter_mm"]) for r in rows])
    ids = [r["case_id"] for r in rows]
    train, test = parts == "train", parts == "test"
    require(len(rows) == len(set(ids)) == 1344, "case count")
    require(len(set(zip([r["leak_location_id"] for r in rows], y))) == 1344, "location × diameter")
    for split, n, k in (("train", 118, 24), ("validation", 25, 5), ("test", 25, 5)):
        require(all(sum((parts == split) & (y == d)) == n for d in D), split)
        require(len({r["segment_id"] for r in rows if r["split"] == split}) == k, split)
    require(len(counts) == 176 and len(by_segment) == 110, "held-out score rows")
    require({r["segment_id"] for r in rows if r["split"] == "test"} == set(SEGMENTS), "test IDs")

    # Reconstruct features independently. Each prediction sees the 60 s window only.
    raw, full, flat, peak, inputs = [], [], [], [], []
    with ZipFile(package / "管道工况数据集.zip", metadata_encoding="gb18030") as z:
        for r in rows:
            require(Path(r["zip_path"]).stem == "D" + r["leak_diameter_mm"], "class vs filename")
            p = loadmat(BytesIO(z.read(r["zip_path"])))[r["mat_variable"]]
            require(p.shape == (39, 3001) and p.dtype == np.float32 and np.isfinite(p).all(),
                    r["case_id"] + " matrix")
            full.append(sha256(p.tobytes()).digest())
            raw.append(sha256(p[:, 399:1001].tobytes()).digest())
            flat.append(np.all(p == p[:, :1]))
            delta = 1000 * np.abs(p[:, 400:1001].astype(float) - p[:, [399]])
            peak.append(delta.max())
            a = delta[:, ::10]
            inputs.append(np.log1p(np.r_[a.max(axis=0), a.mean(axis=0)]).astype("f4"))
    for key in ("segment_id", "leak_location_id"):
        groups = [r[key] for r in rows]
        require(len(set(groups)) == (34 if key == "segment_id" else 168), key)
        require(len(set(zip(groups, parts))) == len(set(groups)), key + " overlap")
    require(len(set(zip(full, parts))) == len(set(full)) == 1343, "full-matrix overlap")

    pred_rows = read(folder / "predictions.csv")
    pred = {r["case_id"]: r for r in pred_rows}
    held = np.flatnonzero(~train)
    require(len(pred_rows) == len(pred) == 400 and set(pred) == {ids[i] for i in held},
            "prediction IDs")
    for i in held:
        r = pred[ids[i]]
        require((r["split"], r["segment"], int(r["true_mm"]), int(r["flat"])) ==
                (parts[i], rows[i]["segment_id"], y[i], int(flat[i])), ids[i])
    centers = np.array([np.median(np.array(peak)[train & (y == d)]) for d in D])
    x = np.array(inputs, dtype=float)
    references = x[train]
    for i in held:
        nearest = np.argmin(np.sum((references - x[i]) ** 2, axis=1))
        require(y[train][nearest] == int(pred[ids[i]]["1NN"]), ids[i] + " nearest")
        require(D[np.argmin(abs(centers - peak[i]))] == int(pred[ids[i]]["Peak"]), ids[i] + " peak")

    def matches(values):
        known = {v for v, include in zip(values, train) if include}
        return np.array([v in known for v in values]) & test

    overlap = matches(raw)
    require(np.array_equal(overlap, matches([v.tobytes() for v in inputs])), "input repeats")
    require((sum(overlap), sum(test & flat)) == (3, 2), "sensitivity counts")
    print("Test errors by seed and segment", *SEGMENTS)
    for subset, mask in (("validation", parts == "validation"), ("test", test),
                         ("test_nonflat", test & ~np.array(flat)),
                         ("test_no_shared_inputs", test & ~overlap)):
        selected = np.flatnonzero(mask)
        seg = np.array([rows[i]["segment_id"] for i in selected])
        for model in MODELS:
            keys = [model] if model in MODELS[:2] else [f"{model}_{s}" for s in (11, 23, 47)]
            stats = []
            for key in keys:
                labels = np.array([int(pred[ids[i]][key]) for i in selected])
                require(np.isin(labels, D).all(), key + " classes")
                cm = confusion(y[mask], labels)
                stats.append([cm.trace() / len(labels), macro_f1(cm)])
                if subset in ("validation", "test"):
                    def same(r):
                        return (r["subset"], r["model"], r["seed"]) == (subset, model, key.partition("_")[2])
                    for index, diameter in enumerate(D):
                        row, = [r for r in filter(same, counts) if int(r["true_mm"]) == diameter]
                        require(list(cm[index]) == [int(row[f"pred_{d}"]) for d in D], "confusion")
                    for s in set(seg):
                        row, = [r for r in filter(same, by_segment) if r["segment"] == s]
                        m = confusion(y[mask][seg == s], labels[seg == s])
                        require(m.sum() == int(row["n"]) == 40 and m.trace() == int(row["correct"]), s)
                        np.testing.assert_allclose([float(row["accuracy"]), float(row["macro_f1"])],
                                                   [m.trace() / 40, macro_f1(m)], rtol=0, atol=1e-12)
                if subset == "test":
                    errors = [int(sum((seg == s) & (labels != y[mask]))) for s in SEGMENTS]
                    print(key, *errors)
            summary, = [r for r in scores if r["model"] == model and r["subset"] == subset]
            require(int(summary["n"]) == len(selected) and int(summary["runs"]) == len(stats), model)
            for j, field in enumerate(("accuracy", "macro_f1")):
                vals = np.array(stats)[:, j]
                np.testing.assert_allclose(float(summary[field]), vals.mean(), rtol=0, atol=1e-12)
                if len(vals) > 1:
                    np.testing.assert_allclose(float(summary[field + "_sd"]), vals.std(ddof=1),
                                               rtol=0, atol=1e-12)
            print(subset, model, len(selected), "accuracy and macro F1", np.mean(stats, axis=0))
    if tables != package:
        files = [p.relative_to(tables) for p in tables.rglob("*") if p.is_file()]
        changed = [str(p) for p in files if (package / p).read_bytes() != (tables / p).read_bytes()]
        require(len(files) == 26 and not changed, f"{len(files)} outputs, differences {changed}")
        print("All 26 regenerated files are byte-identical to the supplied files.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("package", type=Path, help="Extracted candidate root with original data ZIP")
    cli.add_argument("--tables", type=Path, help="Regenerated output root (default: candidate root)")
    args = cli.parse_args()
    audit(args.package, args.tables or args.package)
