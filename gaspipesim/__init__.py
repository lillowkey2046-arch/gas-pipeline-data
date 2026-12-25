"""Load GasPipeSim pressure records and split the four-diameter subset."""
from pathlib import Path
import csv
import numpy as np

ROOT = Path(__file__).resolve().parent
DOMAINS = ("G1", "G2", "G3", "G4")


def records():
    """Return the full index. CSV fields are strings, including binary flags."""
    with (ROOT / "records.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def pressure(record_id):
    """Read one float32 matrix in stored units. Channels are rows."""
    domain = record_id.partition("_")[0]
    if domain not in DOMAINS:
        raise ValueError("Unknown group")
    with np.load(ROOT / "pressure" / f"{domain}.npz", allow_pickle=False) as data:
        return data[record_id]


def features(p):
    """Two 61-sample traces, using the same numerical scale in every group."""
    p = np.asarray(p)
    if p.ndim != 2 or p.shape[1] != 3001:
        raise ValueError("Expected (channels, 3001)")
    base = p[:, 399:400].astype(np.float64)
    delta = np.abs(p[:, 400:1001:10].astype(np.float64) - base) * 1000
    return np.log1p(np.stack((delta.max(axis=0), delta.mean(axis=0)))).astype(np.float32)


def common4():
    """Return a dict of aligned arrays. Only X is a classifier input."""
    with np.load(ROOT / "common4.npz", allow_pickle=False) as data:
        return {key: data[key] for key in data.files}


def split(data, domain, method="domain", fold=None):
    """Return train and test row indices. No validation data are taken from test."""
    if domain not in DOMAINS:
        raise ValueError(f"Choose one of {DOMAINS}")
    here = data["domain"] == domain
    if method == "domain":
        if fold is not None:
            raise ValueError("A group holdout has no fold number")
        train, test = ~here, here
    elif method in ("position", "segment"):
        if fold not in (1, 2, 3, 4, 5):
            raise ValueError("Use a fold number from 1 through 5")
        test = here & (data[method + "_fold"] == fold)
        # Block duplicates linked to test, including across segment boundaries.
        blocked = np.isin(data["component"], data["component"][test])
        train = here & ~test & ~blocked
    else:
        raise ValueError("Choose domain, position or segment")
    return np.flatnonzero(train), np.flatnonzero(test)

