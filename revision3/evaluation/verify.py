"""Independent nearest-neighbour recheck, label ambiguity and train-mask audit."""
from collections import Counter, defaultdict
import argparse
import csv
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.io import loadmat

from protocol import inputs, read, write, require


def sig(x):
    return sha256(np.asarray(x, dtype="<f4", order="C").tobytes()).digest()


def check(project, raw, out):
    require(not out.exists(), "Choose a new output CSV")
    rows, archive = inputs(project)
    scenarios = read(raw/"scenarios.csv")
    profiles = {(int(r["channels"]),int(r["window_s"])) for r in scenarios}
    profiles = sorted(profiles)
    part = np.array([r["split"] for r in rows])
    labels = np.array([int(r["leak_diameter_mm"]) for r in rows])
    features = defaultdict(list)
    hashes = defaultdict(list)
    with ZipFile(archive, metadata_encoding="gb18030") as z:
        for r in rows:
            p = loadmat(BytesIO(z.read(r["zip_path"])))[r["mat_variable"]]
            require(sig(p).hex() == r["pressure_sha256"], "Data check failed")
            for n, t in profiles:
                u = p if n == 39 else np.delete(p, [9,10,25], axis=0)
                a = np.abs(u[:,400:401+10*t:10].astype("f8") - u[:,399:400]) * 1000
                x = np.log1p(np.r_[a.max(axis=0), a.mean(axis=0)]).astype("f4")
                features[n,t].append(x)
                hashes[n,t].append((r["group_id"], sig(u), sig(u[:,399:401+10*t]), sig(x)))
    held_indices = np.flatnonzero(part != "train")
    preds = read(raw/"predictions.csv")
    membership = read(raw/"membership.csv")
    checks = []
    for scenario in scenarios:
        name = scenario["scenario"]
        n, t = int(scenario["channels"]),int(scenario["window_s"])
        mode = scenario["selection"]
        k = dict(original=0, grouped=1, filtered=4)[mode]
        hx = hashes[n,t]
        reserved = [{hx[i][j] for i in held_indices} for j in range(k)]
        keep = np.array([part[i] != "train" or
                         not any(hx[i][j] in reserved[j] for j in range(k)) for i in range(len(rows))])
        train = np.flatnonzero(keep & (part == "train"))
        reported = [(r["case_id"],r["included"]) for r in membership if r["scenario"]==name]
        require(reported == [(r["case_id"], str(int(b))) for r,b in zip(rows,keep,strict=True)]
                and len(train) == int(scenario["n_train"]), f"{name}: wrong membership")
        x = np.asarray(features[n,t],dtype=np.float64)
        a = x[train]
        nearest = {}
        for i in held_indices:
            j = train[np.square(a-x[i]).cumsum(axis=1)[:, -1].argmin()]
            nearest[rows[i]["case_id"]] = str(labels[j])
        require(nearest == {r["case_id"]:r["1NN"] for r in preds if r["scenario"]==name},
                f"{name}: 1NN mismatch")
        for subset in ("validation", "test"):
            indices = np.flatnonzero(part == subset)
            for j, layer in enumerate(("group_id","matrix","window","features")):
                known = {hx[i][j] for i in train}
                matched = sum(hx[i][j] in known for i in indices)
                expected = [r for r in read(raw/"overlap.csv")
                            if r["scenario"]==name and r["key"]==layer and
                            r["left"]=="train" and r["right"]==subset]
                require(len(expected)==1 and matched==int(expected[0]["right_with_match"]),
                        f"{name}: inconsistent overlap")
                if layer=="group_id":
                    continue
                by = defaultdict(Counter)
                for i in indices:
                    by[hx[i][j]][int(labels[i])] += 1
                clash = [v for v in by.values() if len(v)>1]
                best = sum(max(freq.values()) for freq in by.values())
                checks.append(dict(scenario=name,subset=subset,n=len(indices),key=layer,
                                   distinct_inputs=len(by),matched_in_training=matched,
                                   groups_with_multiple_diameters=len(clash),
                                   cases_in_conflicting_groups=sum(sum(v.values()) for v in clash),
                                   max_correct_consistent_mapping=best))
    write(out,checks)
    print(f"Verified {len(scenarios)*len(rows)} membership flags and {len(preds)} 1NN predictions.")


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project",type=Path)
    p.add_argument("raw",type=Path)
    p.add_argument("output_csv",type=Path)
    args=p.parse_args()
    check(args.project,args.raw,args.output_csv)

