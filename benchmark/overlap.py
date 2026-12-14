"""Post-hoc input audit. No model refitting, relabelling or changes to the main split."""
import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from prepare import HERE, check, matrix, read, require_version, write
from run import MAIN, aggregate, features, load_index
from check import independent_score


def posthoc(archive, index, out):
    require_version(archive)
    rows = load_index(index)
    matches = []
    groups = defaultdict(list)
    with ZipFile(archive, metadata_encoding="gb18030") as z:
        for r in rows:
            x = matrix(z, r)
            peak, trace = features(x, *MAIN)
            for name, a in (("raw_39.9_100s", x[:, 399:1001]), ("two_traces", trace)):
                h = sha256(a.astype("<f4", copy=False).tobytes(order="C")).hexdigest()
                groups[name, h].append((r, peak))
    shared = defaultdict(set)
    for (name, h), items in groups.items():
        if len(items) < 2:
            continue
        training = any(r["split"] == "train" for r, _ in items)
        for r, peak in items:
            if training and r["split"] != "train":
                shared[name, r["split"]].add(r["case_id"])
            matches.append(dict(representation=name, sha256=h, split=r["split"], case_id=r["case_id"],
                                peak_60s_kpa=peak, flat_full_record=int(r["flat"])))
    write(out / "input_matches.csv", matches)
    for r in read(out / "fixed/input_overlap.csv"):
        check(len(shared[r["input"], r["split"]]) == int(r["present_in_train"]), "overlap count")
    omit = shared["raw_39.9_100s", "test"] | shared["two_traces", "test"]
    test = [r for r in read(out / "fixed/predictions.csv") if r["split"] == "test"]
    sub = [r for r in test if r["case_id"] not in omit]
    check(len(sub) == 197, "unexpected number of nonmatching test inputs")
    runs = []
    for r in read(out / "fixed/runs.csv"):
        if r["subset"] != "test":
            continue
        key = r["model"] + ("_" + r["seed"] if r["seed"] else "")
        correct, acc, f1 = independent_score(sub, key)
        runs.append(dict(subset="test_no_shared_inputs", model=r["model"], seed=r["seed"],
                         n=len(sub), correct=correct, accuracy=acc, macro_f1=f1))
    write(out / "posthoc_runs.csv", runs)
    write(out / "posthoc_summary.csv", aggregate(runs))


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("archive", type=Path)
    a.add_argument("results", type=Path)
    a.add_argument("--index", type=Path, default=HERE.parent / "metadata")
    args = a.parse_args()
    posthoc(args.archive, args.index, args.results)
