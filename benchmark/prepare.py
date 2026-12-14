import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.io import loadmat


ARCHIVE_BLOB = "50a9de6d2a757cfc9ca65c00dc3b0c9402d5d8af"
CLASS_COUNTS = {
    "normal": 10,
    "pressure_adjustment": 20,
    "flow_adjustment": 120,
    "leak": 1356,
    "valve_closure": 280,
}
CLASSES = {
    ("正常-0", "正常-00"): ("normal", "正常运行"),
    ("正常-0", "调压-01"): ("pressure_adjustment", "调压"),
    ("正常-0", "调流-02"): ("flow_adjustment", "调流"),
    ("异常-1", "泄露-10"): ("leak", "泄漏"),
    ("异常-1", "阀门关断-11"): ("valve_closure", "阀门关断"),
}
MANIFEST_FIELDS = (
    "case_id", "zip_path", "case_type", "case_type_zh", "is_anomaly",
    "event_onset_s", "inlet_pressure_mpa", "inlet_flow_10k_m3_per_day",
    "inlet_conditions_source", "event_station_code", "target_pressure_mpa",
    "station_flow_change_pct", "valve_name", "segment_id", "leak_point_in_segment",
    "leak_location_id",
    "leak_diameter_mm", "leak_group", "matched_normal_case_id",
    "mat_variable", "sensor_count", "sample_count",
    "sample_interval_s", "pressure_unit", "pressure_dtype",
    "is_pressure_constant_over_time", "pressure_duplicate_group_id",
    "pressure_duplicate_group_size", "pressure_duplicate_group_label_conflict",
)


def parse_case(zip_path, event_onset_s):
    root, category, *parts = zip_path.split("/")
    case_type, case_type_zh = CLASSES[root, category]
    row = {
        "zip_path": zip_path,
        "case_type": case_type,
        "case_type_zh": case_type_zh,
        "is_anomaly": int(root == "异常-1"),
        "inlet_conditions_source": "zip_path",
    }
    if case_type != "normal":
        row["event_onset_s"] = event_onset_s

    if case_type == "leak":
        segment, point_folder, filename = parts
        point = re.fullmatch(r"(P[1-5])-10[0-4]", point_folder)[1]
        diameter, pressure_code, flow = re.fullmatch(
            r"D(\d+)(?:_首站P(84|95)_Q(1119))?\.mat", filename
        ).groups()
        if pressure_code:
            pressure = str(Decimal(pressure_code) / 10)
            leak_group = "supplementary"
        else:
            pressure, flow = "9.0", "1400"
            leak_group = "base"
            row["inlet_conditions_source"] = "dataset_readme"
        scenario = f"leak_{segment}_{point}_D{diameter}"
        row.update(
            segment_id=segment, leak_point_in_segment=point, leak_location_id=f"{segment}/{point}",
            leak_diameter_mm=int(diameter), leak_group=leak_group,
            matched_normal_case_id=f"normal_P{pressure}_Q{flow}",
        )
    else:
        flow = re.fullmatch(r"输量(\d+)\.mat", parts[-1])[1]
        if case_type == "normal":
            pressure = re.fullmatch(r"首站(\d+\.\d+)MPa-\d+", parts[0])[1]
            scenario = "normal"
        elif case_type == "pressure_adjustment":
            pressure = re.fullmatch(r"起始(\d+\.\d+)MPa-\d+", parts[0])[1]
            target = re.fullmatch(r"目标(\d+\.\d+)MPa", parts[1])[1]
            row.update(event_station_code="JP", target_pressure_mpa=target)
            scenario = f"{case_type}_to_P{target}"
        elif case_type == "flow_adjustment":
            station = re.fullmatch(r"([A-Z]+)-\d+", parts[0])[1]
            change = {"减100%": -100, "减50%": -50, "增流20%": 20}[parts[1]]
            pressure = re.fullmatch(r"首站(\d+\.\d+)MPa", parts[2])[1]
            row.update(event_station_code=station, station_flow_change_pct=change)
            scenario = f"{case_type}_{station}_{'down' if change < 0 else 'up'}{abs(change)}pct"
        else:
            pressure = re.fullmatch(r"首站(\d+\.\d+)MPa-\d+", parts[0])[1]
            valve = re.fullmatch(r"([FG]\d+)阀室", parts[1])[1]
            row["valve_name"] = parts[1]
            scenario = f"{case_type}_{valve}"

    row.update(
        case_id=f"{scenario}_P{pressure}_Q{flow}",
        inlet_pressure_mpa=pressure, inlet_flow_10k_m3_per_day=int(flow),
    )
    return row


# This is a frozen split, identical to the surviving rows in the original segment split.
VALIDATION = {6, 8, 19, 23, 29}
TEST = {1, 10, 16, 27, 33}
DIAMETERS = [25, 50, 100, 150, 200, 300, 400, 600]
SPLITS = ("train", "validation", "test")
BASE_FIELDS = ("split", "case_id", "segment_id", "leak_location_id",
               "leak_diameter_mm", "zip_path", "mat_variable")
EXTRA = ("nominal_normal_id", "pre40_equals_normal", "pre40_max_gap_kpa",
         "peak20_kpa", "peak60_kpa", "peak260_kpa", "first_1kpa_delay_s",
         "raq_max_gap_kpa", "bwl_max_gap_kpa", "quality_flags",
         "segment_fold", "pressure_sha256")
HERE = Path(__file__).resolve().parent


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows, fields=None):
    fields = fields or tuple(rows[0])
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    check(read(path) == [{k: str(r.get(k, "")) for k in fields} for r in rows],
          f"CSV roundtrip failed for {path}")


def require_version(path):
    raw = path.read_bytes()
    git = hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()
    check(git == ARCHIVE_BLOB, f"Unexpected ZIP Git blob {git}. Use the pinned 1786-case ZIP.")
    return hashlib.sha256(raw).hexdigest()


def matrix(z, row):
    data = loadmat(BytesIO(z.read(row["zip_path"])))
    names = [k for k in data if not k.startswith("__")]
    check(len(names) == 1 and names[0].endswith("_DE_time"), row["zip_path"])
    key = names[0]
    check(key == row.get("mat_variable", key), row["zip_path"])
    row["mat_variable"] = key
    p = data[key]
    check(p.shape == (39, 3001) and p.dtype.name == "float32" and np.isfinite(p).all(),
          row["zip_path"])
    return p


def fold(segment):
    n = int(segment[1:])
    return "test" if n in TEST else ("validation" if n in VALIDATION else "train")


def grid_checks(rows):
    for key in ("case_id", "zip_path", "mat_variable"):
        check(len({r[key] for r in rows}) == len(rows), f"Duplicate {key}")
    counts = Counter(r["case_type"] for r in rows)
    check(counts == CLASS_COUNTS, counts)
    base = [r for r in rows if r.get("leak_group") == "base"]
    extra = [r for r in rows if r.get("leak_group") == "supplementary"]
    check({(r["leak_location_id"], r["leak_diameter_mm"]) for r in base} ==
          {(f"S{i}/P{j}", d) for i in range(1,35) for j in range(1,6) for d in DIAMETERS
           if not (i in (15,18) and j == 1)}, "Base grid mismatch")
    check({(r["leak_location_id"], r["leak_diameter_mm"], r["inlet_pressure_mpa"],
            r["inlet_flow_10k_m3_per_day"]) for r in extra} ==
          {(f"S{i}/P3", d, pressure, 1119) for i in (3,16,30) for d in (25,100)
           for pressure in ("8.4","9.5")}, "Supplementary grid mismatch")
    split = Counter(r["segment_fold"] for r in base)
    check(split == {"train":944, "validation":200, "test":200}, split)
    for key in ("segment_id", "leak_location_id", "pressure_sha256"):
        groups = defaultdict(set)
        for r in base + extra:
            groups[r[key]].add(r["segment_fold"])
        check(all(len(x) == 1 for x in groups.values()), f"Leaking {key}")
    return sorted(base, key=lambda r:(SPLITS.index(r["segment_fold"]),
                    int(r["segment_id"][1:]),r["leak_point_in_segment"],r["leak_diameter_mm"]))


def one_record(r, p, ref):
    x = p.astype(np.float64)
    onset = 400
    # Compare each channel to its own last pre-event value. Endpoints are included.
    amp = np.max(np.abs(x[:,onset:] - x[:,onset-1:onset]), axis=0)*1000
    hit = np.flatnonzero(amp >= 1.0)
    pre = p[:,:onset]
    match = bool(np.array_equal(pre, ref))
    r.update(sensor_count=39, sample_count=3001, sample_interval_s=0.1,
             pressure_unit="MPa", pressure_dtype="float32",
             is_pressure_constant_over_time=int(np.all(p == p[:,:1])),
             pressure_sha256=hashlib.sha256(p.astype("<f4", copy=False).tobytes(order="C")).hexdigest(),
             pre40_equals_normal=int(match),
             pre40_max_gap_kpa=float(np.max(np.abs(x[:,:onset]-ref))*1000),
             raq_max_gap_kpa=float(np.max(np.abs(x[9]-x[10]))*1000),
             bwl_max_gap_kpa=float(np.max(np.abs(x[24]-x[25]))*1000))
    for seconds in (20,60,260):
        r[f"peak{seconds}_kpa"] = float(amp[:10*seconds+1].max())
    if hit.size and r["case_type"] != "normal":
        r["first_1kpa_delay_s"] = int(hit[0])/10
    if match:
        r["matched_normal_case_id"] = r["nominal_normal_id"]
    if r["case_type"] == "leak":
        r["segment_fold"] = fold(r["segment_id"])


def run(path, out):
    sha = require_version(path)
    rows, duplicates, refs = [], defaultdict(list), {}
    with ZipFile(path, metadata_encoding="gb18030") as z:
        files = [p for p in z.namelist() if p.endswith(".mat")]
        check(len(files)==len(set(files))==1786, "MAT count or paths")
        for name in sorted(files):
            r = parse_case(name, 40.0)
            r.pop("matched_normal_case_id", None)
            r["nominal_normal_id"] = "normal_P{}_Q{}".format(r["inlet_pressure_mpa"],
                                                            r["inlet_flow_10k_m3_per_day"])
            if r["case_type"]=="normal":
                refs[r["case_id"]] = matrix(z,r)[:,:400].copy()
            rows.append(r)
        for r in rows:
            p = matrix(z,r)
            one_record(r, p, refs[r["nominal_normal_id"]])
            duplicates[r["pressure_sha256"]].append(r)
    base = grid_checks(rows)
    for digest, group in duplicates.items():
        if len(group)>1:
            for r in group:
                r.update(pressure_duplicate_group_id="dup-"+digest[:12],
                         pressure_duplicate_group_size=len(group),
                         pressure_duplicate_group_label_conflict=int(len({t["is_anomaly"] for t in group})>1))
    for r in rows:
        flags = []
        if r.get("pressure_duplicate_group_label_conflict"):
            flags.append("same_pressure_different_labels")
        if r["case_type"]!="normal" and r["is_pressure_constant_over_time"]:
            flags.append("flat_event")
        if r["raq_max_gap_kpa"]>0:
            flags.append("raq_pair_differs")
        if not r["pre40_equals_normal"]:
            flags.append("baseline_differs")
        r["quality_flags"] = "|".join(flags)
    out.mkdir(parents=True, exist_ok=True)
    write(out/"manifest.csv", rows, MANIFEST_FIELDS + EXTRA)
    write(out/"split.csv", [dict(r, split=r["segment_fold"]) for r in base], BASE_FIELDS)
    write(out/"flags.csv", [r for r in rows if r["quality_flags"]],
          ("case_id","quality_flags","case_type_zh","zip_path","nominal_normal_id",
           "pre40_max_gap_kpa","peak260_kpa","raq_max_gap_kpa","pressure_duplicate_group_id",
           "segment_fold"))
    groups = {}
    for s in SPLITS:
        subset = [r for r in base if r["segment_fold"]==s]
        groups[s] = {"n":len(subset),
                     "segments":sorted({r["segment_id"] for r in subset}, key=lambda v:int(v[1:])),
                     "locations":len({r["leak_location_id"] for r in subset}),
                     "n_per_diameter":dict(sorted(Counter(r["leak_diameter_mm"] for r in subset).items())),
                     "n_raq_diff":sum(r["raq_max_gap_kpa"]>0 for r in subset),
                     "n_flat":sum(r["is_pressure_constant_over_time"] for r in subset)}
    audit = dict(commit="0e9cb2be231b892ffac90a12ac7295e03cc40f53", git_blob=ARCHIVE_BLOB,
                 archive_sha256=sha, n_cases=len(rows), counts=dict(Counter(r["case_type"] for r in rows)),
                 matrix_shape=[39,3001], nonfinite=0, distinct_matrices=len(duplicates),
                 shared_matrices=[[r["case_id"] for r in g] for g in duplicates.values() if len(g)>1],
                 flag_counts=Counter(f for r in rows for f in r["quality_flags"].split("|") if f),
                 n_flagged=sum(bool(r["quality_flags"]) for r in rows),
                 max_bwl_gap_kpa=max(r["bwl_max_gap_kpa"] for r in rows),
                 n_baseline_mismatches_by_class=Counter(r["case_type"] for r in rows if not r["pre40_equals_normal"]),
                 split=groups, cross_fold_duplicate_matrices=0, cross_fold_segments=0,
                 cross_fold_locations=0)
    (out/"audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2)+"\n",encoding="utf8")
    print(json.dumps(audit, ensure_ascii=False))
    return rows


if __name__ == "__main__":
    a = argparse.ArgumentParser(description="Create the 1786-case index and segment split.")
    a.add_argument("archive", type=Path)
    a.add_argument("out", type=Path)
    args = a.parse_args()
    run(args.archive, args.out)
