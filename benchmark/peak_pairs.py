"""Compare flow adjustments and leaks with equal 60 s peak changes, after scoring."""
import argparse
from collections import defaultdict
import hashlib
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from prepare import HERE, check, matrix, read, require_version, write

FLOW = "flow_adjustment_DD_down100pct_P9.0_Q1400"
LEAK = "leak_S3_P4_D50_P9.0_Q1400"


def trace(p):
    # 39.9 s is the baseline. Preserve the 10 Hz samples from 40.0 through 100.0 s.
    x = p[:, 399:1001].astype(np.float64)
    return np.max(np.abs(x[:, 1:] - x[:, :1]), axis=0) * 1000


def delay(y):
    hits = np.flatnonzero(y >= 1)
    return int(hits[0]) / 10 if hits.size else ""


def compare_peaks(archive, index, output):
    require_version(archive)
    rows = [r for r in read(index / "manifest.csv")
            if (r["inlet_pressure_mpa"], r["inlet_flow_10k_m3_per_day"]) == ("9.0", "1400")
            and (r["case_type"] == "flow_adjustment" or r["leak_group"] == "base")]
    flows, leaks = [], defaultdict(list)
    hashes, times, example = {}, {}, {}
    with ZipFile(archive, metadata_encoding="gb18030") as z:
        for r in rows:
            key = r["case_id"]
            p = matrix(z, r)
            y = trace(p)
            peak = float(y.max())
            check(peak == float(r["peak60_kpa"]), key)
            hashes[key] = hashlib.sha256(p[:, 400:1001].tobytes()).digest()
            times[key] = delay(y)
            if key in (FLOW, LEAK):
                example[key] = y
            if r["case_type"] == "flow_adjustment":
                flows.append((key, peak))
            else:
                leaks[peak].append(key)
    check(len(hashes) == len(rows) == 1356 and len(flows) == 12, "cohort size")
    pairs = []
    for flow, peak in flows:
        # Match exact float values before formatting. Retain unmatched controls.
        matches = leaks.get(peak, [])
        for leak in matches or [""]:
            pairs.append(dict(flow_case_id=flow, peak60_kpa=peak, n_matches=len(matches),
                              leak_case_id=leak, flow_delay_s=times[flow],
                              leak_delay_s=times.get(leak, ""),
                              identical_window=int(hashes[flow] == hashes[leak]) if leak else ""))
    check(len(pairs) == 46 and sum(not r["leak_case_id"] for r in pairs) == 2, "pair counts")
    check(not any(r["identical_window"] for r in pairs), "unexpected identical pair")
    check(example[FLOW].max() == example[LEAK].max(), "example peak mismatch")
    output.mkdir(parents=True, exist_ok=True)
    write(output / "peak_pairs.csv", pairs)
    write(output / "example_traces.csv", [
        dict(elapsed_s=i / 10, flow_kpa=float(a), leak_kpa=float(b))
        for i, (a, b) in enumerate(zip(example[FLOW], example[LEAK], strict=True))])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--archive", type=Path, default=HERE.parent / "管道工况数据集.zip")
    args = parser.parse_args()
    if any((args.output / f).exists() for f in ("peak_pairs.csv", "example_traces.csv")):
        parser.error("Choose a directory without previous pair outputs.")
    compare_peaks(args.archive, HERE.parent / "metadata", args.output)
