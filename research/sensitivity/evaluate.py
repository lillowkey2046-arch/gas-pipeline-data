"""Post-benchmark, validation-only pressure sensitivity checks. See plan.md."""

import argparse
import hashlib
import sys
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import torch
from scipy.spatial.distance import cdist

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "benchmark"))
import run as bench  # noqa: E402
from prepare import check, read, write, matrix, require_version  # noqa: E402


def features(p):
    d = np.abs(p[:, :, 1:] - p[:, :, :1])
    return np.log1p(np.stack((d.max(axis=1), d.mean(axis=1)), axis=1)).astype(np.float32)


def scenarios(p):
    yield "clean", 0, 0, "", features(p)
    for step in (0.1, 0.5, 1, 5, 10):
        yield "resolution_kpa", step, 0, "", features(np.rint(p / step) * step)
    for seed in range(6101, 6111):
        noise = np.random.default_rng(seed).standard_normal(p.shape)
        for sd in (0.1, 0.5, 1, 2):
            yield "noise_sd_kpa", sd, seed, "", features(p + sd * noise)
    for seed in range(7101, 7111):
        order = np.random.default_rng(seed).permutation(39)
        for count in (4, 10, 20):
            drop = sorted(order[:count])
            ids = " ".join(str(i + 1) for i in drop)
            yield "missing_rows", count, seed, ids, features(np.delete(p, drop, axis=1))
    for dt in (2, 5, 10):
        t = np.arange(61)
        lo = (t // dt) * dt
        hi = np.minimum(lo + dt, 60)
        w = ((t - lo) / dt)[None, None, :]
        y = (1 - w) * p[:, :, 1 + lo] + w * p[:, :, 1 + hi]
        yield "interval_s", dt, 0, "", features(np.concatenate((p[:, :, :1], y), axis=2))


def main(dest):
    check(not dest.exists() or not any(dest.iterdir()), "Use a fresh output directory.")
    archive = ROOT / "管道工况数据集.zip"
    require_version(archive)
    rows = bench.load_index(ROOT / "metadata")
    tr = [r for r in rows if r["split"] == "train"]
    va = [r for r in rows if r["split"] == "validation"]
    check((len(tr), len(va)) == (944, 200), "Unexpected split")
    indices = np.r_[399, 400:1001:10]
    with ZipFile(archive, metadata_encoding="gb18030") as z:

        def extract(r):
            p = matrix(z, r)
            return p[:, indices].astype(float) * 1000

        train = features(np.stack([extract(r) for r in tr]))
        valid = np.stack([extract(r) for r in va])

    def labels(rr):
        return np.array([bench.DIAMETERS.index(int(r["leak_diameter_mm"])) for r in rr])

    y = labels(tr)
    target = labels(va)
    reference = read(ROOT / "results/development/predictions.csv")
    check([r["case_id"] for r in reference] == [r["case_id"] for r in va], "Case order")
    conditions = list(scenarios(valid))
    check(len(conditions) == 79, "Scenario count")
    xe = np.concatenate([a[-1] for a in conditions])
    x = np.concatenate((train, xe))
    train_mask = np.arange(len(x)) < len(train)
    padded = np.r_[y, np.full(len(xe), -1, dtype=np.int64)]
    scores = []

    def collect(model, seed, pred):
        column = model + ("_" + str(seed) if seed else "")
        expected = [int(r[column]) for r in reference]
        check(bench.LABELS[pred[:200]].tolist() == expected, "Clean control mismatch " + column)
        for (stress, level, draw, mask, _), v in zip(
            conditions, pred.reshape(-1, 200), strict=True
        ):
            s, cm = bench.score(target, v)
            scores.append(
                dict(
                    model=model,
                    seed=seed,
                    stress=stress,
                    level=level,
                    draw=draw,
                    excluded_rows=mask,
                    **s,
                    recall_25=float(cm[0, 0] / cm[0].sum()),
                    prediction_sha256=hashlib.sha256(v.astype("u1").tobytes()).hexdigest(),
                )
            )

    flatten = train.reshape(len(train), -1)
    predictions = [
        y[cdist(a.reshape(200, -1), flatten, "sqeuclidean").argmin(axis=1)] for *_, a in conditions
    ]
    collect("1NN", "", np.concatenate(predictions))
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    for seed in bench.SEEDS:
        print("GRU", seed, flush=True)
        collect("GRU", seed, bench.fit("GRU", x, padded, train_mask, ~train_mask, seed))
    by_condition = defaultdict(list)
    for s in scores:
        by_condition[s["model"], s["stress"], s["level"]].append(s)
    summary = []
    for (model, stress, level), rs in by_condition.items():
        draws = sorted({r["draw"] for r in rs})
        entry = dict(
            model=model,
            stress=stress,
            level=level,
            cases=200,
            draws=len(draws),
            model_runs=len(rs) // len(draws),
        )
        for name in ("accuracy", "macro_f1", "recall_25"):
            v = [np.mean([r[name] for r in rs if r["draw"] == d]) for d in draws]
            entry[name] = float(np.mean(v))
            entry[name + "_min"] = float(min(v))
            entry[name + "_max"] = float(max(v))
        summary.append(entry)
    check(len(summary) == 32 and len(scores) == 316, "Incomplete scores")
    dest.mkdir(exist_ok=True, parents=True)
    write(dest / "runs.csv", scores)
    write(dest / "summary.csv", summary)
    print("All clean predictions matched. Wrote", len(scores), "run rows.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    main(parser.parse_args().out)
