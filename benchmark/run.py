"""Frozen 60 s diameter benchmark. Development mode never loads test matrices."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import scipy
from scipy.spatial.distance import cdist

from prepare import DIAMETERS, HERE, check, fold, matrix, read, require_version, write

SPLIT_HASH = "54cd4372c2b6a65d5f74b0d3090aa00f8ee2fd63dcf99baf8662682af3dce9ef"
MANIFEST_HASH = "26bd94362cc23606d9d87a17bfbccbe2c47a8645d961eb589c6d829063f665e6"
LABELS = np.array(DIAMETERS)
SEEDS = (11, 23, 47)
NETWORKS = ("CNN", "LSTM", "GRU")
MAIN = ("all", 60)
CHANNELS = {"all": np.arange(39), "no_10_11": np.delete(np.arange(39), [9, 10]),
            "no_26": np.delete(np.arange(39), 25), "stride2": np.arange(0, 39, 2),
            "stride4": np.arange(0, 39, 4)}
CONDITIONS = [MAIN, ("all", 20), ("all", 260)] + [(k, 60) for k in list(CHANNELS)[1:]]


def digest(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def load_index(folder):
    check(digest(folder / "split.csv") == SPLIT_HASH, "split.csv differs from the frozen protocol")
    check(digest(folder / "manifest.csv") == MANIFEST_HASH, "manifest.csv differs from source")
    records = read(folder / "split.csv")
    refs = {r["case_id"]: r for r in read(folder / "manifest.csv") if r["leak_group"] == "base"}
    check(len(records) == len(refs) == len({r["case_id"] for r in records}) == 1344, "index size")
    for r in records:
        ref = refs[r["case_id"]]
        check(all(ref[k] == r[k] for k in r if k != "split"), r["case_id"])
        check(r["split"] == ref["segment_fold"] == fold(r["segment_id"]), "wrong segment")
        r["flat"] = ref["is_pressure_constant_over_time"] == "1"
    for group in ("segment_id", "leak_location_id", "pressure_sha256"):
        by = {}
        for r in records:
            k = refs[r["case_id"]][group]
            check(by.setdefault(k, r["split"]) == r["split"], f"{group} crosses partitions")
    for part, n in [("train", 118), ("validation", 25), ("test", 25)]:
        sub = [r for r in records if r["split"] == part]
        check(len(set(r["leak_location_id"] for r in sub)) == n, "location count")
        for d in DIAMETERS:
            check(sum(int(r["leak_diameter_mm"]) == d for r in sub) == n, "class balance")
    check({r["case_id"] for r in records if r["flat"]} ==
          {f"leak_S1_P1_D{d}_P9.0_Q1400" for d in (25, 50)}, "flat subset")
    return records


def features(x, selection, seconds):
    # Slice first, then take absolute differences with respect to 39.9 s.
    p = x[CHANNELS[selection], 399:401 + 10 * seconds].astype(np.float64)
    a = np.abs(p[:, 1:] - p[:, :1]) * 1000
    hi = a.max(axis=0)
    trace = np.stack((hi[::10], a[:, ::10].mean(axis=0)))
    return hi.max(), np.log1p(trace).astype(np.float32)


def load_features(archive, rows, sensitivity=False):
    keys = CONDITIONS if sensitivity else [MAIN]
    data = {k: [] for k in keys}
    pre, raw, full = [], [], set()
    with ZipFile(archive, metadata_encoding="gb18030") as z:
        for r in rows:
            x = matrix(z, r)
            pre.append(hashlib.sha256(x[:, :400].tobytes()).hexdigest())
            raw.append(hashlib.sha256(x[:, 399:1001].tobytes()).hexdigest())
            full.add(hashlib.sha256(x.tobytes()).hexdigest())
            for k in keys:
                data[k].append(features(x, *k))
    check(len(set(pre)) == 1, "pre-action profiles differ")
    values = {k: (np.array([p for p, _ in v]), np.stack([t for _, t in v])) for k, v in data.items()}
    return values, raw, len(full)


def simple(p, x, y, train, evaluation):
    centers = np.array([np.median(p[train & (y == c)]) for c in range(8)])
    flat = x.reshape(len(x), -1)
    distances = cdist(flat[evaluation], flat[train], metric="sqeuclidean")
    return {"Peak": np.abs(p[evaluation, None] - centers).argmin(1),
            "1NN": y[train][distances.argmin(1)]}


def fit(kind, x, y, train, evaluation, seed):
    import torch
    from torch import nn

    class Recurrent(nn.Module):
        def __init__(self):
            super().__init__()
            cell = nn.LSTM if kind == "LSTM" else nn.GRU
            self.cell = cell(2, 32, batch_first=True)

        def forward(self, z):
            output, _ = self.cell(z.transpose(1, 2))
            return output.transpose(1, 2)

    torch.manual_seed(seed)
    encoder = (nn.Sequential(nn.Conv1d(2, 16, 5, padding=2), nn.ReLU(),
                             nn.Conv1d(16, 32, 5, padding=2), nn.ReLU())
               if kind == "CNN" else Recurrent())
    net = nn.Sequential(encoder, nn.AdaptiveAvgPool1d(6), nn.Flatten(),
                        nn.Linear(192, 48), nn.ReLU(), nn.Linear(48, 8))
    opt = torch.optim.AdamW(net.parameters(), lr=0.003, weight_decay=0.01)
    xt, yt = torch.from_numpy(x[train]), torch.from_numpy(y[train]).long()
    for _ in range(40):
        net.train()
        for batch in torch.randperm(len(xt)).split(64):
            opt.zero_grad()
            loss = nn.functional.cross_entropy(net(xt[batch]), yt[batch])
            loss.backward()
            opt.step()
    net.eval()
    with torch.no_grad():
        return net(torch.from_numpy(x[evaluation])).argmax(1).numpy()


def score(y, pred):
    cm = np.zeros((8, 8), dtype=int)
    np.add.at(cm, (y, pred), 1)
    den = cm.sum(0) + cm.sum(1)
    f = np.divide(2 * cm.diagonal(), den, out=np.zeros(8), where=den > 0)
    return dict(n=len(y), correct=int(cm.trace()), accuracy=float(cm.trace() / len(y)),
                macro_f1=float(f.mean())), cm


def development(rows, values, y, train, valid, out):
    comparisons, internal = [], []
    for (group, w), (p, x) in values.items():
        for name, pred in simple(p, x, y, train, valid).items():
            comparisons.append(dict(model=name, channels=group, n_channels=len(CHANNELS[group]),
                                    window_s=w, **score(y[valid], pred)[0]))
    seg = np.array([r["segment_id"] for r in rows])
    p, x = values[MAIN]
    for s in sorted(set(seg[train]), key=lambda z: int(z[1:])):
        held = train & (seg == s)
        for name, pred in simple(p, x, y, train & ~held, held).items():
            internal.append(dict(model=name, segment=s, **score(y[held], pred)[0]))
    write(out / "validation_sensitivity.csv", comparisons)
    write(out / "train_loso.csv", internal)


def aggregate(runs):
    result = []
    for subset, model in dict.fromkeys((r["subset"], r["model"]) for r in runs):
        sub = [r for r in runs if (r["subset"], r["model"]) == (subset, model)]
        r = dict(subset=subset, model=model, n=sub[0]["n"], runs=len(sub))
        for field in ("accuracy", "macro_f1"):
            v = [z[field] for z in sub]
            r[field] = float(np.mean(v))
            r[field + "_sd"] = float(np.std(v, ddof=1)) if len(sub) > 1 else ""
        result.append(r)
    return result


def run(archive, index, out, test=False, simple_only=False):
    sha = require_version(archive)
    all_rows = load_index(index)
    rows = [r for r in all_rows if test or r["split"] != "test"]
    out.mkdir(parents=True, exist_ok=True)
    groups = np.array([r["split"] for r in rows])
    y = np.array([DIAMETERS.index(int(r["leak_diameter_mm"])) for r in rows])
    train, valid = groups == "train", groups == "validation"
    evaluation = ~train
    values, raw, distinct = load_features(archive, rows, sensitivity=not test)
    if not test:
        development(rows, values, y, train, valid, out)
    p, x = values[MAIN]
    estimates = {(k, ""): v for k, v in simple(p, x, y, train, evaluation).items()}
    if not simple_only:
        import torch
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        for kind in NETWORKS:
            for seed in SEEDS:
                print(f"Fitting {kind}, seed {seed}", flush=True)
                estimates[kind, seed] = fit(kind, x, y, train, evaluation, seed)
    ev = [r for r in rows if r["split"] != "train"]
    n = len(ev)
    seg = np.array([r["segment_id"] for r in ev])
    flat = np.array([r["flat"] for r in ev])
    labels = y[evaluation]
    masks = {"validation": groups[evaluation] == "validation"}
    if test:
        masks["test"] = groups[evaluation] == "test"
        masks["test_nonflat"] = masks["test"] & ~flat
    predictions = [dict(case_id=r["case_id"], segment=r["segment_id"], split=r["split"],
                        true_mm=r["leak_diameter_mm"], flat=int(r["flat"])) for r in ev]
    metrics, segments, confusion = [], [], []
    for (kind, seed), pred in estimates.items():
        check(len(pred) == n, "predictions missing")
        for row, val in zip(predictions, pred, strict=True):
            row[kind + (f"_{seed}" if seed else "")] = int(LABELS[val])
        for subset, mask in masks.items():
            key = dict(subset=subset, model=kind, seed=seed)
            stats, cm = score(labels[mask], pred[mask])
            metrics.append({**key, **stats})
            if subset == "test_nonflat":
                continue
            for s in sorted(set(seg[mask]), key=lambda k: int(k[1:])):
                idx = mask & (seg == s)
                segments.append(dict(**key, segment=s, **score(labels[idx], pred[idx])[0]))
            for i, d in enumerate(DIAMETERS):
                counts = {f"pred_{mm}": int(cm[i, j]) for j, mm in enumerate(DIAMETERS)}
                confusion.append(dict(**key, true_mm=d, n=int(cm[i].sum()),
                                      recall=float(cm[i, i] / cm[i].sum()), **counts))
    diagnostics = []
    for name, fingerprints in [("raw_39.9_100s", raw),
                               ("two_traces", [hashlib.sha256(t.tobytes()).hexdigest() for t in x])]:
        tr = {h for h, keep in zip(fingerprints, train) if keep}
        for subset in ("validation", "test") if test else ("validation",):
            hashes = [h for h, g in zip(fingerprints, groups) if g == subset]
            diagnostics.append(dict(input=name, split=subset, n=len(hashes),
                                    unique=len(set(hashes)), present_in_train=sum(h in tr for h in hashes)))
    for filename, records in [("summary", aggregate(metrics)), ("runs", metrics),
                              ("by_segment", segments), ("confusion", confusion),
                              ("predictions", predictions), ("input_overlap", diagnostics)]:
        write(out / (filename + ".csv"), records)
    config = dict(zip_sha256=sha, split_lf_sha256=SPLIT_HASH,
                  code_lf_sha256=digest(Path(__file__)), python=sys.version.split()[0],
                  numpy=np.__version__, scipy=scipy.__version__, n_train=int(train.sum()),
                  n_validation=int(valid.sum()), n_test=int((groups == "test").sum()),
                  n_distinct_full_matrices=distinct, n_pre_action_profiles=1,
                  channels={k: (idx + 1).tolist() for k, idx in CHANNELS.items()})
    if not simple_only:
        config.update(torch=str(torch.__version__), device="cpu", seeds=SEEDS, epochs=40)
    (out / "config.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("archive", type=Path)
    a.add_argument("output", type=Path)
    a.add_argument("--index", type=Path, default=HERE.parent / "metadata")
    a.add_argument("--test", action="store_true", help="Evaluate the frozen test split as well")
    a.add_argument("--simple", action="store_true", help="Skip neural networks")
    args = a.parse_args()
    run(args.archive, args.index, args.output, args.test, args.simple)
