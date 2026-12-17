"""Read-only inputs and retrospective overlap checks for the pipeline diameter task."""
from collections import Counter, defaultdict
import csv
import hashlib
from io import BytesIO
from itertools import combinations
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.io import loadmat
from scipy.spatial.distance import cdist

ZIP_HASH = "fbdf2d8b588c1899f65f2f56e547b11eb6b94459ace861f6bafece41c83e1b73"
PINS = {
    "metadata/split.csv": "54cd4372c2b6a65d5f74b0d3090aa00f8ee2fd63dcf99baf8662682af3dce9ef",
    "metadata/manifest.csv": "26bd94362cc23606d9d87a17bfbccbe2c47a8645d961eb589c6d829063f665e6",
    "results/fixed/predictions.csv": "c1c15d109a3ee8ac5b57ef0912568970c4d0ee40b3e10d022639bc41e001acb3",
    "position_groups.csv": "04b092f40362e5cb9714bc08e5d9077d9e03451a3947050976f6d43de54fb2b5",
}
DIAMETERS = [25, 50, 100, 150, 200, 300, 400, 600]
SEEDS = (11, 23, 47)
WINDOWS = (10, 30, 60, 120)
PROFILES = [(39, t) for t in WINDOWS] + [(36, 60)]
PARTS = ("train", "validation", "test")
BASE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def hash_lf(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def digest(a):
    return hashlib.sha256(a.astype("<f4", copy=False).tobytes(order="C")).hexdigest()


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as src:
        return list(csv.DictReader(src))


def write(path, records):
    with path.open("x", encoding="utf-8-sig", newline="") as dst:
        writer = csv.DictWriter(dst, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def inputs(project):
    archive = project / "管道工况数据集.zip"
    require(hashlib.sha256(archive.read_bytes()).hexdigest() == ZIP_HASH, "Archive changed")
    for name, checksum in PINS.items():
        folder = BASE if name == "position_groups.csv" else project
        require(hash_lf(folder / name) == checksum, f"Different {name}")
    records = read(project / "metadata/split.csv")
    manifest = {r["case_id"]: r for r in read(project / "metadata/manifest.csv")
                if r["leak_group"] == "base"}
    groups = {r["leak_location_id"]: r["group_id"] for r in read(BASE / "position_groups.csv")}
    require(len(records) == len(manifest) == 1344 and len(groups) == 168
            and len(set(groups.values())) == 137, "Unexpected input dimensions")
    for row in records:
        m = manifest[row["case_id"]]
        require(row["split"] == m["segment_fold"]
                and all(m[k] == v for k, v in row.items() if k != "split"), "Wrong metadata")
        row["group_id"] = groups[row["leak_location_id"]]
        row["pressure_sha256"] = m["pressure_sha256"]
    require(Counter(r["split"] for r in records) == dict(train=944, validation=200, test=200),
            "Unexpected split")
    return records, archive


def channels(n):
    return np.arange(39) if n == 39 else np.delete(np.arange(39), [9, 10, 25])


def transform(records, archive):
    traces = {profile: [] for profile in PROFILES}
    keys = {profile: defaultdict(list) for profile in PROFILES}
    with ZipFile(archive, metadata_encoding="gb18030") as z:
        for row in records:
            h = loadmat(BytesIO(z.read(row["zip_path"])))[row["mat_variable"]]
            require(h.shape == (39, 3001) and h.dtype == np.float32
                    and digest(h) == row["pressure_sha256"], "Incorrect MAT matrix")
            full = {n: digest(h[channels(n)]) for n in (39, 36)}
            for n, t in PROFILES:
                window = h[channels(n), 399:401+10*t]
                p = window.astype(np.float64)
                a = np.abs(p[:, 1:] - p[:, :1]) * 1000.0
                x = np.log1p(np.stack((a.max(axis=0)[::10], a[:, ::10].mean(axis=0)))).astype(np.float32)
                traces[(n, t)].append(x)
                fields = keys[(n, t)]
                for k in ("segment_id", "leak_location_id", "group_id"):
                    fields[k].append(row[k])
                fields["matrix"].append(full[n])
                fields["window"].append(digest(window))
                fields["features"].append(digest(x))
    return {k: np.stack(values) for k, values in traces.items()}, keys


def exclusions(part, fields):
    """Only training membership, held-out membership, and input equality matter."""
    train = part == "train"
    masks = {}
    for name, values in fields.items():
        a = np.asarray(values)
        masks[name] = train & np.isin(a, a[~train])
    return masks


def overlap(part, profile, fields, mask, label):
    result = []
    for name, values in fields.items():
        a = np.asarray(values)
        for left, right in combinations(PARTS, 2):
            l = a[(part == left) & ~mask]
            r = a[(part == right) & ~mask]
            result.append(dict(selection=label, channels=profile[0], window_s=profile[1],
                               key=name, left=left, right=right, n_left=len(l), n_right=len(r),
                               distinct_left=len(set(l)), distinct_right=len(set(r)),
                               shared_keys=len(set(l) & set(r)), left_with_match=int(np.isin(l, r).sum()),
                               right_with_match=int(np.isin(r, l).sum())))
    return result


def nearest(x, y, train, held):
    z = x.reshape(len(x), -1)
    d = cdist(z[held], z[train], metric="sqeuclidean")
    return y[train][d.argmin(axis=1)]


def fit_job(x, y, train, held, seed):
    import torch
    from torch import nn
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(seed)

    class Encoder(nn.Module):
        def __init__(self):
            super().__init__()
            self.cell = nn.GRU(2, 32, batch_first=True)

        def forward(self, z):
            output, _ = self.cell(z.transpose(1, 2))
            return output.transpose(1, 2)

    model = nn.Sequential(Encoder(), nn.AdaptiveAvgPool1d(6), nn.Flatten(),
                          nn.Linear(192, 48), nn.ReLU(), nn.Linear(48, 8))
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.003, weight_decay=0.01)
    features = torch.from_numpy(x[train])
    labels = torch.from_numpy(y[train]).long()
    for _ in range(40):
        model.train()
        for batch in torch.randperm(len(features)).split(64):
            optimizer.zero_grad()
            loss = nn.functional.cross_entropy(model(features[batch]), labels[batch])
            loss.backward()
            optimizer.step()
    model.eval()
    with torch.no_grad():
        return model(torch.from_numpy(x[held])).argmax(1).numpy()



def plan(part, keys):
    """Fix the entire grid by training masks and window lengths before fitting."""
    masks = {p: exclusions(part, keys[p]) for p in PROFILES}
    original = np.zeros(len(part), dtype=bool)
    spatial = masks[(39, 60)]["group_id"]
    unique = {p: np.any(list(masks[p].values()), axis=0) for p in PROFILES}
    require(spatial.sum() == 152 and unique[(39, 60)].sum() == 154, "Unexpected cohort")
    require(np.array_equal(unique[(39, 60)], unique[(36, 60)]), "Channel cohorts changed")
    items = [("original", 39, 60, original), ("grouped", 39, 60, spatial),
             ("filtered", 39, 60, unique[(39, 60)]), ("filtered", 36, 60, unique[(36, 60)])]
    items += [("grouped", 39, t, spatial) for t in WINDOWS if t != 60]
    items += [("filtered", 39, t, unique[39, t]) for t in WINDOWS if t != 60]
    grid = {}
    for selection, n, t, mask in items:
        name = f"{selection}_{n}ch_{t}s"
        require(not np.any(mask & (part != "train")), "A held-out case was excluded")
        checks = overlap(part, (n, t), keys[(n, t)], mask, selection)
        for r in checks:
            if selection != "original" and r["key"] == "group_id":
                require(r["shared_keys"] == 0, "Cumulative groups overlap")
            if selection == "filtered" and (r["left"] == "train" or t >= 60):
                require(r["shared_keys"] == 0, "Filtered inputs still overlap")
        meta = dict(scenario=name, selection=selection, channels=n, window_s=t,
                    n_train=int(((part == "train") & ~mask).sum()))
        grid[name] = (meta, mask, masks[n, t], checks)
    return grid

