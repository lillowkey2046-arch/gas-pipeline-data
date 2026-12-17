"""Read one compressed case or verify all cases. Requires only NumPy."""
import argparse
import csv
import hashlib
from pathlib import Path

import numpy as np


def labels(folder):
    with (Path(folder) / "labels.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def base_split(rows, name):
    """Indices into the model collection, preserving the published benchmark order."""
    if name not in {"train", "validation", "test"}:
        raise ValueError("Invalid base split")
    keep = [r for r in rows if r["base_split"] == name]
    return [int(r["index0"]) for r in sorted(keep, key=lambda r: int(r["split_rank_1based"]))]


def read_case(folder, index=0):
    """Return one MPa matrix, time vector, channel IDs, and its label row."""
    rows = labels(folder)
    if not 0 <= index < len(rows):
        raise IndexError("Case index out of bounds")
    row = rows[index]
    with np.load(Path(folder) / "pressure.npz", allow_pickle=False) as arrays:
        if arrays["case_id"][index] != row["case_id"] or index != int(row["index0"]):
            raise ValueError("Label row does not match NPZ")
        return arrays[row["npz_key"]], arrays["time_s"], arrays["channel_id"], row


def verify(folder):
    """Read all compressed arrays and validate both file and per-matrix hashes."""
    folder = Path(folder)
    expected = {"pressure.npz", "channels.csv", "labels.csv", "quality.csv",
                "pressure_targets.csv", "summary.json"}
    lines = (folder / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    hashes = dict(line.split("  ", 1)[::-1] for line in lines)
    if set(hashes) != expected or len(lines) != len(expected):
        raise ValueError("Unexpected checksum list")
    for name, target in hashes.items():
        if hashlib.sha256((folder/name).read_bytes()).hexdigest() != target:
            raise ValueError(f"File checksum mismatch: {name}")
    rows = labels(folder)
    with (folder / "quality.csv").open(encoding="utf-8-sig") as f:
        qa = list(csv.DictReader(f))
    with (folder / "channels.csv").open(encoding="utf-8-sig") as f:
        channels = [r["channel_id"] for r in csv.DictReader(f)]
    with np.load(folder / "pressure.npz", allow_pickle=False) as archive:
        ids = archive["case_id"]
        if not (tuple(archive["shape"]) == (1786,39,3001)
                and len(rows) == len(qa) == len(set(ids)) == len(ids) == 1786
                and np.array_equal(channels, archive["channel_id"])
                and np.array_equal(archive["time_s"], np.arange(3001)/10)):
            raise ValueError("Axis check failed")
        for i,(r,q) in enumerate(zip(rows,qa,strict=True)):
            p = archive[r["npz_key"]]
            if not (int(r["index0"]) == i and r["npz_key"] == f"p{i:04}"
                    and r["case_id"] == ids[i] == q["case_id"]
                    and p.shape == (39,3001) and p.dtype == np.dtype("<f4")
                    and np.isfinite(p).all()
                    and hashlib.sha256(p.tobytes()).hexdigest() == q["model_sha256"]):
                raise ValueError(f"Matrix verification failed at index {i}")
    print(f"Verified {len(rows)} matrices and {len(hashes)} file checksums.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--index", type=int, default=0, help="zero-based index in labels.csv")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify:
        verify(args.folder)
    pressure, seconds, channel_ids, row = read_case(args.folder, args.index)
    print(row["case_id"], pressure.shape, pressure.dtype, "MPa")
    print(f"{channel_ids[0]} at {seconds[0]:.1f} s: {pressure[0,0]:.4f} MPa")
    print(f"{channel_ids[-1]} at {seconds[-1]:.1f} s: {pressure[-1,-1]:.4f} MPa")

