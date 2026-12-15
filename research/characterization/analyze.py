"""Post hoc dataset checks. Run after the fixed benchmark. No models are fitted."""

import argparse
import hashlib
import sys
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.spatial.distance import cdist

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "benchmark"))
from prepare import DIAMETERS, check, matrix, read, require_version, write
from run import features, load_index

ROOT = Path(__file__).resolve().parents[2]
WINDOWS = (20, 60, 260)
MAIN = (9.0, 1400)
SUPPLEMENTARY = [(8.4, 1119), (9.5, 1119)]
RESULTS = ROOT / "results"


def condition(row):
    return float(row["inlet_pressure_mpa"]), int(row["inlet_flow_10k_m3_per_day"])


def coverage(records):
    by = defaultdict(Counter)
    for r in records:
        key = r["leak_group"] or r["case_type"]
        by[condition(r)][key] += 1
    check(len(by) == 10, "Expected ten inlet settings")
    rows = []
    for (p, q), c in sorted(by.items()):
        check(
            c["normal"] == 1
            and c["flow_adjustment"] == 12
            and c["pressure_adjustment"] == 2
            and c["valve_closure"] == 28,
            "Unexpected non-leak coverage",
        )
        rows.append(
            dict(
                inlet_pressure_mpa=p,
                inlet_flow_10k_m3_per_day=q,
                normal=c["normal"],
                pressure_adjustment=c["pressure_adjustment"],
                flow_adjustment=c["flow_adjustment"],
                valve_closure=c["valve_closure"],
                leak=c["base"] + c["supplementary"],
                leak_base=c["base"],
                leak_supplementary=c["supplementary"],
                total=c.total(),
            )
        )
    return rows


def extract(records):
    """Recompute signal summaries in float64 before any reporting or rounding."""
    archive = ROOT / "管道工况数据集.zip"
    require_version(archive)
    vectors, signals = {}, {}
    with ZipFile(archive, metadata_encoding="gb18030") as z:
        normal = {
            condition(r): matrix(z, r)[:, :400]
            for r in records
            if r["case_type"] == "normal" and condition(r) in [MAIN, *SUPPLEMENTARY]
        }
        for r in records:
            if not (
                r["case_type"] == "leak"
                or (condition(r) == MAIN and r["case_type"] == "flow_adjustment")
            ):
                continue
            key = r["case_id"]
            p = matrix(z, r)
            check(
                hashlib.sha256(p.astype("<f4").tobytes()).hexdigest() == r["pressure_sha256"], key
            )
            check(
                np.array_equal(p[:, :400], normal[condition(r)]),
                "Pre-event profile differs from normal: " + key,
            )
            if r["leak_group"] == "base":
                vectors[key] = features(p, "all", 60)[1].ravel()
            x = p.astype(float)
            signed = (x[:, 400:] - x[:, 399:400]) * 1000
            amp = np.abs(signed).max(axis=0)
            peaks = {w: float(amp[: w * 10 + 1].max()) for w in WINDOWS}
            check(all(peaks[w] == float(r[f"peak{w}_kpa"]) for w in WINDOWS), key)
            hits = np.flatnonzero(amp >= 1)
            delay = int(hits[0]) / 10 if hits.size else ""
            check(str(delay) == r["first_1kpa_delay_s"], "Delay mismatch: " + key)
            hi, lo = signed[:, :601].max(), signed[:, :601].min()
            sign = (
                "flat"
                if peaks[60] == 0
                else ("both" if hi == -lo else ("rise" if hi > -lo else "fall"))
            )
            signals[key] = dict(
                peaks=peaks, sign=sign, delay=delay, peak_time_s=int(amp[:601].argmax()) / 10
            )
    check(len(vectors) == 1344 and len(signals) == 1368, "Unexpected signal count")
    return vectors, signals


def characterize_peaks(records, signals):
    grid = defaultdict(dict)
    cross = []
    for r in records:
        if r["case_type"] != "leak":
            continue
        loc, d = r["leak_location_id"], int(r["leak_diameter_mm"])
        v = signals[r["case_id"]]
        if r["leak_group"] == "base":
            check(condition(r) == MAIN and d not in grid[loc], r["case_id"])
            grid[loc][d] = v["peaks"]
        if loc in ("S3/P3", "S16/P3", "S30/P3") and d in (25, 100):
            p, q = condition(r)
            cross.append(
                dict(
                    case_id=r["case_id"],
                    location=loc,
                    diameter_mm=d,
                    inlet_pressure_mpa=p,
                    inlet_flow_10k_m3_per_day=q,
                    peak60_kpa=v["peaks"][60],
                    peak260_kpa=v["peaks"][260],
                    first_1kpa_s=v["delay"],
                    group=r["leak_group"],
                )
            )
    check(
        len(grid) == 168 and all(sorted(g) == DIAMETERS for g in grid.values()),
        "Incomplete diameter grid",
    )
    cross.sort(
        key=lambda x: (
            int(x["location"].split("/")[0][1:]),
            x["diameter_mm"],
            x["inlet_pressure_mpa"],
        )
    )
    pairs = {(r["location"], r["diameter_mm"], *condition(r)) for r in cross}
    expected = {
        (s, d, p, q)
        for s in ("S3/P3", "S16/P3", "S30/P3")
        for d in (25, 100)
        for p, q in [MAIN, *SUPPLEMENTARY]
    }
    check(pairs == expected and len(cross) == 18, "Missing or duplicated supplementary match")
    summary, order, exceptions = [], [], []
    for w in WINDOWS:
        values = np.array([[g[d][w] for d in DIAMETERS] for g in grid.values()])
        for d, column in zip(DIAMETERS, values.T, strict=True):
            stats = dict(
                zip(
                    ("min_kpa", "q25_kpa", "median_kpa", "q75_kpa", "max_kpa"),
                    np.percentile(column, [0, 25, 50, 75, 100], method="linear"),
                    strict=True,
                )
            )
            summary.append(dict(window_s=w, diameter_mm=d, n=len(column), **stats))
        delta = np.diff(values, axis=1)
        up, down = (delta > 0).all(axis=1), (delta < 0).any(axis=1)
        order.append(
            dict(
                window_s=w, strict=up.sum(), tied_only=(~up & ~down).sum(), any_decrease=down.sum()
            )
        )
        for i, j in zip(*np.where(delta <= 0), strict=True):
            exceptions.append(
                dict(
                    window_s=w,
                    location=list(grid)[i],
                    smaller_mm=DIAMETERS[j],
                    larger_mm=DIAMETERS[j + 1],
                    smaller_peak_kpa=values[i, j],
                    larger_peak_kpa=values[i, j + 1],
                    delta_kpa=delta[i, j],
                )
            )
    return summary, order, exceptions, cross


def pair_characteristics(records, signals):
    """Join all exact matches to the reference pair table. Keep repeated events explicit."""
    by_peak = defaultdict(list)
    flows = {}
    for r in records:
        key = r["case_id"]
        if condition(r) == MAIN and key in signals:
            peak = signals[key]["peaks"][60]
            if r["case_type"] == "flow_adjustment":
                flows[key] = peak
            else:
                by_peak[peak].append(key)
    matched = []
    source = read(RESULTS / "peak_pairs.csv")
    observed = {(r["flow_case_id"], r["leak_case_id"]) for r in source}
    expected = {(f, leak) for f, p in flows.items() for leak in by_peak.get(p, [""])}
    check(observed == expected and len(observed) == len(source) == 46, "Pair set changed")
    for r in source:
        f, leak = r["flow_case_id"], r["leak_case_id"]
        if not leak:
            continue
        a, b = signals[f], signals[leak]
        for name, v in (("flow", a), ("leak", b)):
            t = v["delay"]
            check(
                r[f"{name}_delay_s"] == (str(t) if t != "" and t <= 60 else ""),
                "Threshold mismatch",
            )
        check(a["peaks"][60] == b["peaks"][60] == float(r["peak60_kpa"]), "Peak mismatch")
        matched.append(
            dict(
                flow_case_id=f,
                leak_case_id=leak,
                peak60_kpa=a["peaks"][60],
                flow_direction=a["sign"],
                leak_direction=b["sign"],
                flow_peak_s=a["peak_time_s"],
                leak_peak_s=b["peak_time_s"],
                flow_delay_s=r["flow_delay_s"],
                leak_delay_s=r["leak_delay_s"],
            )
        )
    check(len(matched) == 44, "Expected 44 matched pairs")
    return matched


def error_types(index, vectors, signals):
    """Reproduce existing 1-NN predictions in split order, including the first tie rule."""
    ids = [r["case_id"] for r in index]
    x = np.stack([vectors[k] for k in ids])
    segment = np.array([r["segment_id"] for r in index])
    training = np.array([r["split"] == "train" for r in index])
    testing = np.array([r["split"] == "test" for r in index])
    y = np.array([DIAMETERS.index(int(r["leak_diameter_mm"])) for r in index])
    fixed = {
        r["case_id"]: int(r["1NN"])
        for r in read(RESULTS / "fixed/predictions.csv")
        if r["split"] == "test"
    }
    internal = {
        r["segment"]: (int(r["n"]), int(r["correct"]))
        for r in read(RESULTS / "development/train_loso.csv")
        if r["model"] == "1NN"
    }
    check(set(fixed) == {ids[i] for i in np.flatnonzero(testing)}, "Missing test predictions")
    check(set(internal) == set(segment[training]), "Incomplete internal folds")
    scores, mistakes = [], []
    for cohort, mask in [("test", testing), ("train_loso", training)]:
        for s in sorted(set(segment[mask]), key=lambda x: int(x[1:])):
            held = np.flatnonzero(mask & (segment == s))
            reference = np.flatnonzero(training & (segment != s))
            ds = cdist(x[held], x[reference], metric="sqeuclidean")
            nearest = reference[ds.argmin(axis=1)]
            gap = y[nearest] - y[held]
            n, correct = len(held), (gap == 0).sum()
            if cohort == "train_loso":
                check((n, correct) == internal[s], "Internal result mismatch: " + s)
            else:
                check(
                    all(
                        DIAMETERS[y[j]] == fixed[ids[i]]
                        for i, j in zip(held, nearest, strict=True)
                    ),
                    "Fixed test mismatch: " + s,
                )
            low = np.array([signals[ids[i]]["peaks"][60] < 1 for i in held])
            scores.append(
                dict(
                    cohort=cohort,
                    segment=s,
                    n=n,
                    correct=correct,
                    under=(gap < 0).sum(),
                    over=(gap > 0).sum(),
                    adjacent=(abs(gap) == 1).sum(),
                    wider=(abs(gap) > 1).sum(),
                    sub_1kpa=low.sum(),
                    sub_1kpa_errors=(low & (gap != 0)).sum(),
                )
            )
            for k in np.flatnonzero(gap):
                i, j = held[k], nearest[k]
                mistakes.append(
                    dict(
                        cohort=cohort,
                        case_id=ids[i],
                        nearest_case_id=ids[j],
                        true_mm=DIAMETERS[y[i]],
                        predicted_mm=DIAMETERS[y[j]],
                        class_steps=gap[k],
                        peak60_kpa=signals[ids[i]]["peaks"][60],
                        exact_feature_match=int(ds[k].min() == 0),
                    )
                )
    return scores, mistakes


def main(out):
    check(
        not out.exists() or (out.is_dir() and not any(out.iterdir())),
        "Choose a new or empty output folder",
    )
    index = load_index(ROOT / "metadata")
    records = read(ROOT / "metadata/manifest.csv")
    check(len(records) == len({r["case_id"] for r in records}) == 1786, "Record count")
    vectors, signals = extract(records)
    peaks, order, exceptions, cross = characterize_peaks(records, signals)
    scores, errors = error_types(index, vectors, signals)
    tables = dict(
        coverage=coverage(records),
        peak_summary=peaks,
        peak_order=order,
        peak_exceptions=exceptions,
        cross_condition=cross,
        peak_pairs=pair_characteristics(records, signals),
        segment_errors=scores,
        mistakes=errors,
    )
    out.mkdir(exist_ok=True, parents=True)
    for name, rows in tables.items():
        write(out / (name + ".csv"), rows)
        print(f"{name}: {len(rows)} rows")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
