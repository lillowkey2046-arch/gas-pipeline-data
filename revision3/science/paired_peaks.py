"""Compare adjacent leak diameters at fixed and different sites across six windows."""

import argparse
import csv
import hashlib
import io
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.io import loadmat

DIAMETERS = (25, 50, 100, 150, 200, 300, 400, 600)
WINDOWS = (10, 20, 30, 60, 120, 260)
STEPS = tuple(zip(DIAMETERS, DIAMETERS[1:]))
SIGNS = (-1, 0, 1)
COUNTS = ("within_increasing", "within_ties", "within_reversed",
          "across_increasing", "across_ties", "across_reversed", "across_total")


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_rows(path, rows):
    with path.open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def measure(root, tables):
    rows = [r for r in read_rows(root / "metadata/manifest.csv") if r["leak_group"] == "base"]
    references = {r["case_id"]: r for r in read_rows(tables / "leak_responses.csv")}
    sites = sorted({r["leak_location_id"] for r in rows})
    if len(sites) != 168 or len(rows) != len(sites) * len(DIAMETERS):
        raise ValueError("Expected the 168-site by 8-diameter base series")
    peaks = np.full((len(WINDOWS), len(DIAMETERS), len(sites)), np.nan)
    examples = []
    with ZipFile(root / "管道工况数据集.zip", metadata_encoding="gb18030") as archive:
        for row in rows:
            case = row["case_id"]
            diameter = int(row["leak_diameter_mm"])
            site = row["leak_location_id"]
            i, j = DIAMETERS.index(diameter), sites.index(site)
            if np.isfinite(peaks[0, i, j]):
                raise ValueError(f"Repeated site and diameter at {case}")
            matrix = loadmat(io.BytesIO(archive.read(row["zip_path"])))[row["mat_variable"]]
            if matrix.shape != (39, 3001) or matrix.dtype.name != "float32":
                raise ValueError(f"Unexpected pressure matrix for {case}")
            digest = hashlib.sha256(matrix.astype("<f4").tobytes(order="C")).hexdigest()
            if digest != row["pressure_sha256"]:
                raise ValueError(f"Pressure checksum mismatch for {case}")

            # Columns 399 and 400 are the 39.9 s reference and the 40.0 s onset.
            p = matrix.astype(np.float64)
            changes = np.abs(p[:, 400:] - p[:, 399:400]) * 1000
            trajectory = np.maximum.accumulate(changes.max(axis=0))
            values = trajectory[np.array(WINDOWS) * 10]
            ref = references[case]
            if not np.array_equal(values, [float(ref[f"peak{t}_kpa"]) for t in WINDOWS]):
                raise ValueError(f"Archived peaks disagree for {case}")
            peaks[:, i, j] = values
            if diameter in (50, 100) and site in ("S4/P3", "S34/P5"):
                first = float(np.flatnonzero(trajectory >= 1)[0]) / 10
                if first != float(ref["first1_s"]):
                    raise ValueError(f"Threshold time mismatch for {case}")
                examples.append(dict(site=site, diameter_mm=diameter, first_1kpa_s=first,
                                     peak60_kpa=values[WINDOWS.index(60)],
                                     peak120_kpa=values[WINDOWS.index(120)],
                                     variable=row["mat_variable"], case_id=case))
    if not np.isfinite(peaks).all() or len(examples) != 4:
        raise ValueError("Incomplete pressure grid")
    return peaks, sorted(examples, key=lambda x: (x["site"], x["diameter_mm"]))


def compare(peaks, tables):
    archived = {(int(r["window_s"]), int(r["smaller_mm"]), int(r["larger_mm"])): r
                for r in read_rows(tables / "diameter_steps.csv") if r["precision"] == "raw"}
    n_sites = peaks.shape[2]
    off_diagonal = ~np.eye(n_sites, dtype=bool)
    pairs, windows, order = [], {}, {}
    for t, values in zip(WINDOWS, peaks):
        # [diameter step, smaller-diameter site, larger-diameter site]
        diff = values[:-1, :, None] - values[1:, None, :]
        within = np.diagonal(diff, axis1=1, axis2=2)
        across = diff[:, off_diagonal]
        if t in (60, 120):
            order[t] = np.sign(across)
        group = []
        for i, (d0, d1) in enumerate(STEPS):
            same = [int(np.count_nonzero(np.sign(within[i]) == s)) for s in SIGNS]
            other = [int(np.count_nonzero(np.sign(across[i]) == s)) for s in SIGNS]
            ref = archived[t, d0, d1]
            if (same != [int(ref[k]) for k in ("n_increasing", "n_ties", "n_decreasing")]
                    or other[2] != int(ref["cross_site_reversals"])
                    or sum(other) != int(ref["cross_site_pairs"])):
                raise ValueError(f"Reference disagreement for {d0} and {d1} mm at {t} s")
            counts = dict(zip(COUNTS, same + other + [sum(other)], strict=True))
            group.append(dict(window_s=t, smaller_mm=d0, larger_mm=d1, **counts))
        pairs.extend(group)
        windows[t] = dict(window_s=t, **{key: sum(r[key] for r in group) for key in COUNTS})

    # Each cell counts the same ordered pairs at both cutoffs.
    transitions = [dict(sign60=i, sign120=j,
                        n=int(np.count_nonzero((order[60] == i) & (order[120] == j))))
                   for i in SIGNS for j in SIGNS]
    for t in (60, 120):
        for sign, field in zip(SIGNS, COUNTS[3:6]):
            total = sum(r["n"] for r in transitions if r[f"sign{t}"] == sign)
            if total != windows[t][field]:
                raise ValueError(f"Transition total disagrees with {field} at {t} s")
    return pairs, list(windows.values()), transitions


def main(root, out, tables=None):
    if out.exists():
        raise FileExistsError(f"Choose a new output directory: {out}")
    tables = tables or root / "revision3/science/tables"
    peaks, examples = measure(root, tables)
    pairs, windows, transitions = compare(peaks, tables)
    out.mkdir(parents=True, exist_ok=False)
    for name, rows in [("examples", examples), ("pairs", pairs), ("windows", windows),
                       ("transitions", transitions)]:
        write_rows(out / (name + ".csv"), rows)
    print(f"Checked {peaks.shape[1] * peaks.shape[2]} leak records, "
          f"{len(pairs)} diameter-window combinations and {sum(r['n'] for r in transitions)} pairs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Repository root")
    parser.add_argument("out", type=Path, help="New directory for the four CSV files")
    parser.add_argument("--tables", type=Path, help="Reference tables produced by analyze.py")
    args = parser.parse_args()
    main(args.root, args.out, args.tables)
