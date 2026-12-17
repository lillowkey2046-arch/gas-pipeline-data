"""Create a precision-harmonized derivative of the fixed 1,786-case pressure archive."""
import argparse
import csv
import hashlib
import io
import json
import re
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np
from scipy.io import loadmat


PINS = {
    "管道工况数据集.zip": "fbdf2d8b588c1899f65f2f56e547b11eb6b94459ace861f6bafece41c83e1b73",
    "metadata/manifest.csv": "26bd94362cc23606d9d87a17bfbccbe2c47a8645d961eb589c6d829063f665e6",
    "metadata/split.csv": "54cd4372c2b6a65d5f74b0d3090aa00f8ee2fd63dcf99baf8662682af3dce9ef",
    "metadata/sensors.csv": "54e48d4fb0ded994330d57cb88982f76ad2e89c9965b9887b55d1038d0098028",
}
COUNTS = dict(leak=1356, valve_closure=280, normal=10, pressure_adjustment=20, flow_adjustment=120)
LABELS = ("case_id case_type is_anomaly event_onset_s inlet_pressure_mpa "
          "inlet_flow_10k_m3_per_day inlet_conditions_source event_station_code "
          "target_pressure_mpa station_flow_change_pct valve_name segment_id "
          "leak_point_in_segment leak_location_id leak_diameter_mm leak_group nominal_normal_id").split()
SHAPE = (1786, 39, 3001)
TIMES = np.arange(SHAPE[2], dtype="<f8") / 10
CHANNELS = np.array([f"C{i:02}" for i in range(1, 40)], dtype="<U3")


def require(ok, context):
    if not ok:
        raise ValueError(f"Data check failed: {context}")


def digest(b):
    return hashlib.sha256(b).hexdigest()


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save_csv(path, rows):
    with path.open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    require(read_csv(path) == [{k: str(v) for k, v in r.items()} for r in rows], path)


def design():
    """Expected filenames, event labels, and pairing keys from the nominal design."""
    pressures = ["8.4", "9.0", "9.5"]
    settings = [*product(pressures, ["807", "1119", "1430"]), ("9.0", "1400")]
    valves = [("%s%02d" % ("G" if i in (2, 4, 6, 11, 18, 20, 26) else "F", i))
              for i in range(1, 29)]
    expected = {}

    def add(kind, p, q, stem, path, **kwargs):
        d = dict.fromkeys(LABELS, "")
        d.update(case_type=kind, is_anomaly=str(int(kind in {"valve_closure", "leak"})),
                 event_onset_s="" if kind == "normal" else "40.0", inlet_pressure_mpa=p,
                 inlet_flow_10k_m3_per_day=q, case_id=f"{stem}_P{p}_Q{q}",
                 nominal_normal_id=f"normal_P{p}_Q{q}", **kwargs)
        d["inlet_conditions_source"] = "dataset_readme" if d["leak_group"] == "base" else "zip_path"
        require(path not in expected, path)
        expected[path] = d

    for p, q in settings:
        k = pressures.index(p)
        file = f"输量{q}.mat"
        add("normal", p, q, "normal", f"正常-0/正常-00/首站{p}MPa-00{k}/{file}")
        for t in pressures:
            if t != p:
                add("pressure_adjustment", p, q, f"pressure_adjustment_to_P{t}",
                    f"正常-0/调压-01/起始{p}MPa-01{1+2*k}/目标{t}MPa/{file}",
                    event_station_code="JP", target_pressure_mpa=t)
        for i, station in enumerate(("DD", "MDL", "RAQ", "NK")):
            for delta, folder in [(-100, "减100%"), (-50, "减50%"), (20, "增流20%")]:
                sign = "down" if delta < 0 else "up"
                add("flow_adjustment", p, q, f"flow_adjustment_{station}_{sign}{abs(delta)}pct",
                    f"正常-0/调流-02/{station}-02{i}/{folder}/首站{p}MPa/{file}",
                    event_station_code=station, station_flow_change_pct=str(delta))
        for v in valves:
            add("valve_closure", p, q, f"valve_closure_{v}",
                f"异常-1/阀门关断-11/首站{p}MPa-11{k}/{v}阀室/{file}", valve_name=v+"阀室")

    for s, j in product(range(1, 35), range(1, 6)):
        if (s, j) in {(15, 1), (18, 1)}:
            continue
        for dia in (25, 50, 100, 150, 200, 300, 400, 600):
            extra = s in (3, 16, 30) and j == 3 and dia in (25, 100)
            for p in (["9.0", "8.4", "9.5"] if extra else ["9.0"]):
                base = p == "9.0"
                ending = "" if base else f"_首站P{p.replace('.', '')}_Q1119"
                add("leak", p, "1400" if base else "1119", f"leak_S{s}_P{j}_D{dia}",
                    f"异常-1/泄露-10/S{s}/P{j}-{99+j}/D{dia}{ending}.mat",
                    segment_id=f"S{s}", leak_point_in_segment=f"P{j}",
                    leak_location_id=f"S{s}/P{j}", leak_diameter_mm=str(dia),
                    leak_group="base" if base else "supplementary")
    return expected


def audit_index(project):
    for name, pin in PINS.items():
        b = (project/name).read_bytes()
        require(digest(b.replace(b"\r\n", b"\n") if name.endswith(".csv") else b) == pin, name)
    rows, split, channels = (read_csv(project/"metadata"/(s+".csv")) for s in ["manifest","split","sensors"])
    require([int(r["mat_row_1based"]) for r in channels] == list(range(1, 40)), "channel order")
    require(len(rows) == SHAPE[0] and Counter(r["case_type"] for r in rows) == COUNTS, "class sizes")
    for key in ["case_id", "zip_path", "mat_variable"]:
        require(len(set(r[key] for r in rows)) == len(rows), "nonunique "+key)
    expected = design()
    require(set(expected) == {r["zip_path"] for r in rows}, "design coverage")
    for r in rows:
        require({k: r[k] for k in LABELS} == expected[r["zip_path"]], r["zip_path"])
        require(re.fullmatch(r"X\d{4}_DE_time", r["mat_variable"]), r["case_id"])
        require([r[k] for k in ["sensor_count", "sample_count", "sample_interval_s",
                               "pressure_unit", "pressure_dtype"]] ==
                ["39", "3001", "0.1", "MPa", "float32"], r["case_id"])
    lookup = {r["case_id"]: r for r in rows if r["leak_group"] == "base"}
    require(len(split) == len(lookup) == len({r["case_id"] for r in split}) == 1344, "split size")
    require(Counter(r["split"] for r in split) == dict(train=944, validation=200, test=200), "folds")
    ranks = {}
    for i, s in enumerate(split, 1):
        r = lookup[s["case_id"]]
        require(s["split"] == r["segment_fold"] and all(r[k] == s[k] for k in s if k != "split"),
                s["case_id"])
        ranks[s["case_id"]] = i
    for key in ["segment_id", "leak_location_id", "pressure_sha256"]:
        groups = defaultdict(set)
        for r in lookup.values():
            groups[r[key]].add(r["segment_fold"])
        require(all(len(g) == 1 for g in groups.values()), f"{key} spans partitions")
    return rows, ranks


def raw_matrix(z, r):
    obj = loadmat(io.BytesIO(z.read(r["zip_path"])))
    require([k for k in obj if not k.startswith("__")] == [r["mat_variable"]], r["case_id"])
    p = obj[r["mat_variable"]]
    require(p.shape == SHAPE[1:] and p.dtype.name == "float32" and np.isfinite(p).all(), r["case_id"])
    p = np.ascontiguousarray(p, dtype="<f4")
    require(digest(p.tobytes()) == r["pressure_sha256"], r["case_id"])
    return p


def normalized(p):
    return np.round(p.astype(np.float64), decimals=4).astype("<f4")


def put(z, key, data):
    buf = io.BytesIO()
    np.save(buf, data, allow_pickle=False)
    z.writestr(ZipInfo(key+".npy"), buf.getvalue(), compress_type=ZIP_DEFLATED, compresslevel=6)


def hit(mask, offset=0):
    hit_indices = np.flatnonzero(mask)
    return (int(hit_indices[0]) + offset) / 10 if hit_indices.size else ""


def features(p):
    d = np.abs(p[:, 400:] - p[:, 399:400]).max(axis=0) * 1000
    return float(d[:601].max()), hit(d >= 1)


def target_row(r, p):
    """Equality to the declared set point at 4 decimal places in MPa."""
    target = float(r["target_pressure_mpa"])
    obs = np.round(p[0], 4)
    up = target > float(r["inlet_pressure_mpa"])
    return dict(case_id=r["case_id"], direction="up" if up else "down",
                setpoint_mpa=target, c01_39_9_mpa=float(obs[399]),
                c01_90_mpa=float(obs[900]), c01_300_mpa=float(obs[3000]),
                gap_90_mpa=round(float(target - obs[900]), 4),
                gap_300_mpa=round(float(target - obs[3000]), 4),
                equal_at_90=int(obs[900] == target), equal_at_300=int(obs[3000] == target),
                first_equal_s=hit(obs[400:] == target, 400))


def compare(r, original, derived, ref):
    x, y = original.astype("f8"), derived.astype("f8")
    pre = x[:, :400]
    changed = original != derived
    ref_pre = ref[:, :400].astype("f8")
    gap = float(np.abs(pre - ref_pre).max()) * 1000
    const = int(np.all(x == x[:, :1]))
    require(np.all(y == y[:, :1]) == bool(const), "changed constant status")
    require(np.array_equal(y[:, :400], ref_pre), "post-rounding pre-window mismatch")
    require(np.array_equal(normalized(derived), derived), "non-idempotent rounding")
    raq, bwl = np.abs(x[9] - x[10]), np.abs(x[24] - x[25])
    for a, b in ((9, 10), (24, 25)):
        require(np.array_equal(x[a] != x[b], y[a] != y[b]), "pair status changed")
    peak, first = features(x)
    peak_y, first_y = features(y)
    require([str(const), str(int(gap == 0)), str(first)] ==
            [r["is_pressure_constant_over_time"], r["pre40_equals_normal"], r["first_1kpa_delay_s"]],
            r["case_id"])
    for field, val in [("pre40_max_gap_kpa", gap), ("raq_max_gap_kpa", raq.max()*1000),
                       ("bwl_max_gap_kpa", bwl.max()*1000), ("peak60_kpa", peak)]:
        require(abs(float(r[field]) - val) < 1e-10, field+" "+r["case_id"])
    return dict(case_id=r["case_id"], raw_sha256=r["pressure_sha256"],
                model_sha256=digest(derived.tobytes()), constant=const,
                raw_pre_equal=int(gap == 0), model_pre_equal=1, raw_pre_gap_kpa=gap,
                changed_cells=int(changed.sum()), changed_pre_cells=int(changed[:, :400].sum()),
                max_round_delta_kpa=float(np.abs(x-y).max()*1000),
                c10_c11_max_kpa=float(raq.max()*1000), c10_c11_first_diff_s=hit(raq > 0),
                c25_c26_max_kpa=float(bwl.max()*1000),
                raw_peak60_kpa=peak, model_peak60_kpa=peak_y,
                raw_first_1kpa_delay_s=first, model_first_1kpa_delay_s=first_y)



def apply_groups(rows, qa):
    groups = defaultdict(list)
    for i, q in enumerate(qa):
        groups[q["raw_sha256"]].append(i)
    derived = Counter(q["model_sha256"] for q in qa)
    for idx in groups.values():
        shared = len(idx)
        binary_conflict = len({rows[i]["is_anomaly"] for i in idx}) > 1
        require(len({qa[i]["model_sha256"] for i in idx}) == 1, "inconsistent rounding")
        for i in idx:
            q, r = qa[i], rows[i]
            require(shared == derived[q["model_sha256"]], "new duplicate group")
            require(shared == int(r["pressure_duplicate_group_size"] or 1) and
                    binary_conflict == bool(int(r["pressure_duplicate_group_label_conflict"] or 0)),
                    "duplicate mismatch")
            flags = []
            if binary_conflict:
                flags.append("same_pressure_different_labels")
            if q["constant"] and r["case_type"] != "normal":
                flags.append("flat_event")
            if q["c10_c11_max_kpa"]:
                flags.append("raq_pair_differs")
            if not q["raw_pre_equal"]:
                flags.append("baseline_differs")
            require("|".join(flags) == r["quality_flags"], q["case_id"])
            q.update(group_size=shared, binary_conflict=int(binary_conflict),
                     raw_flags=r["quality_flags"])


def build(project, out):
    rows, ranks = audit_index(project)
    require(not out.exists(), f"choose a new output directory ({out} already exists)")
    out.mkdir(parents=True)
    ids = np.array([r["case_id"] for r in rows])
    channels = [dict(channel_id=c, mat_row_1based=i,
                     pair_with={10: "C11", 11: "C10", 25: "C26", 26: "C25"}.get(i, ""))
                for i, c in enumerate(CHANNELS, 1)]
    labels, qa, targets = [], [], []
    archive = project / "管道工况数据集.zip"
    with ZipFile(archive, metadata_encoding="gb18030") as raw, ZipFile(out/"pressure.npz", "x") as z:
        require(Counter(i.filename for i in raw.infolist() if not i.is_dir())
                == Counter(r["zip_path"] for r in rows), "MAT member coverage")
        refs = {r["case_id"]: raw_matrix(raw,r) for r in rows if r["case_type"] == "normal"}
        put(z,"case_id",ids)
        put(z,"channel_id",CHANNELS)
        put(z,"time_s",TIMES)
        put(z,"shape",np.array(SHAPE,dtype="<i4"))
        for i, r in enumerate(rows):
            key = f"p{i:04}"
            x = raw_matrix(raw, r)
            y = normalized(x)
            put(z, key, y)
            row = dict(index0=i, npz_key=key, **{k:r[k] for k in LABELS})
            row["base_split"] = r["segment_fold"] if r["leak_group"]=="base" else ""
            row["split_rank_1based"] = ranks.get(r["case_id"], "")
            labels.append(row)
            qa.append(compare(r, x, y, refs[r["nominal_normal_id"]]))
            if r["case_type"] == "pressure_adjustment":
                targets.append(target_row(r, x.astype("f8")))
    apply_groups(rows, qa)
    with np.load(out/"pressure.npz", allow_pickle=False) as z:
        require(len(z.files) == SHAPE[0]+4, "NPZ member count")
        for key, axis in [("case_id",ids),("time_s",TIMES),("channel_id",CHANNELS),("shape",SHAPE)]:
            require(np.array_equal(z[key],axis), key)
        for r,q in zip(labels,qa,strict=True):
            y = z[r["npz_key"]]
            require(y.shape == SHAPE[1:] and y.dtype == np.dtype("<f4")
                    and np.isfinite(y).all() and digest(y.tobytes()) == q["model_sha256"], q["case_id"])
    save_csv(out/"channels.csv", channels)
    save_csv(out/"labels.csv", labels)
    save_csv(out/"quality.csv", qa)
    save_csv(out/"pressure_targets.csv", targets)
    target_summary = {}
    for direction in ["up","down"]:
        t = [r for r in targets if r["direction"] == direction]
        target_summary[direction] = dict(
            n=len(t), equal_at_90=sum(r["equal_at_90"] for r in t),
            equal_at_300=sum(r["equal_at_300"] for r in t),
            ever_equal=sum(r["first_equal_s"] != "" for r in t),
            gap_300_range_mpa=[f(r["gap_300_mpa"] for r in t) for f in (min,max)])
    changed = Counter(r["case_type"] for r,q in zip(rows,qa) if q["changed_cells"])
    changed_pre = Counter(r["case_type"] for r,q in zip(rows,qa) if q["changed_pre_cells"])
    changed_delays = [q for q in qa if q["raw_first_1kpa_delay_s"] != q["model_first_1kpa_delay_s"]]
    comparable = [abs(q["raw_first_1kpa_delay_s"]-q["model_first_1kpa_delay_s"]) for q in changed_delays
                  if q["raw_first_1kpa_delay_s"] != "" and q["model_first_1kpa_delay_s"] != ""]
    summary = dict(
        input_sha256_csv_lf=PINS, class_sizes=COUNTS, shape=SHAPE, finite_values_per_version=int(np.prod(SHAPE)),
        split_counts=Counter(r["base_split"] for r in labels if r["base_split"]),
        checked_labels=len(rows), verified_npz_matrices=len(qa),
        unique_raw_matrices=len({q["raw_sha256"] for q in qa}),
        unique_model_matrices=len({q["model_sha256"] for q in qa}),
        raw_flag_counts=Counter(k for q in qa for k in q["raw_flags"].split("|") if k),
        raw_flagged=sum(bool(q["raw_flags"]) for q in qa),
        c25_c26_differ_count=sum(bool(q["c25_c26_max_kpa"]) for q in qa),
        c10_c11_first_diff_by_100s=sum(q["c10_c11_first_diff_s"] != "" and
                                       q["c10_c11_first_diff_s"] <= 100 for q in qa),
        time_constant=sum(q["constant"] for q in qa),
        changed_pre_by_class=changed_pre, changed_full_by_class=changed,
        changed_cells=sum(q["changed_cells"] for q in qa),
        raw_matching_event_baselines=sum(q["raw_pre_equal"] for q in qa)-len(refs),
        model_matching_event_baselines=sum(q["model_pre_equal"] for q in qa)-len(refs),
        max_raw_baseline_gap_kpa=max(q["raw_pre_gap_kpa"] for q in qa),
        max_abs_rounding_change_kpa=max(q["max_round_delta_kpa"] for q in qa),
        max_abs_peak60_change_kpa=max(abs(q["raw_peak60_kpa"]-q["model_peak60_kpa"]) for q in qa),
        first_1kpa_changed=len(changed_delays), first_1kpa_changed_both_observed=len(comparable),
        first_1kpa_max_abs_shift_when_both_s=round(max(comparable,default=0),1),
        first_1kpa_new_hit=sum(q["raw_first_1kpa_delay_s"] == "" for q in changed_delays),
        first_1kpa_lost_hit=sum(q["model_first_1kpa_delay_s"] == "" for q in changed_delays),
        setpoint_check=target_summary)
    require(changed_pre == changed == {"flow_adjustment":107}, "precision pattern")
    require(summary["unique_model_matrices"] == 1784 and summary["raw_flagged"] == 178,
            "summary counts")
    require(summary["model_matching_event_baselines"] == 1776 and summary["raw_matching_event_baselines"] == 1669,
            "baseline counts")
    require(target_summary["up"]["equal_at_300"] == 0 and target_summary["down"]["equal_at_90"] == 10,
            "target comparison")
    text = json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    (out/"summary.json").write_text(text, encoding="utf-8", newline="\n")
    paths = ["pressure.npz", "channels.csv", "labels.csv", "quality.csv", "pressure_targets.csv", "summary.json"]
    lines = "".join(f"{digest((out/name).read_bytes())}  {name}\n" for name in paths)
    (out/"SHA256SUMS").write_text(lines, encoding="utf-8", newline="\n")
    print(text, end="")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("project", type=Path, help="directory with the source ZIP and metadata/")
    p.add_argument("output", type=Path, help="new output directory")
    args = p.parse_args()
    build(args.project, args.output)

