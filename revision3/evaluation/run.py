"""Evaluate the prespecified retrospective grid using only pinned data and the bundled position groups."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing
from pathlib import Path
import sys

import numpy as np
import scipy

from protocol import (BASE, DIAMETERS, PINS, SEEDS, ZIP_HASH, fit_job, hash_lf,
                      inputs, nearest, plan, read, require, transform, write)


def calculate(project, out, workers):
    import torch
    require(not out.exists(), "Please choose a new output directory")
    out.mkdir(parents=True)
    rows, archive = inputs(project)
    features, keys = transform(rows, archive)
    part = np.array([r["split"] for r in rows])
    held = part != "train"
    held_rows = [r for r in rows if r["split"] != "train"]
    y = np.array([DIAMETERS.index(int(r["leak_diameter_mm"])) for r in rows])
    grid = plan(part, keys)
    reference = {r["case_id"]:r for r in read(project/"results/fixed/predictions.csv")}
    require(set(reference) == {r["case_id"] for r in held_rows}, "Different evaluation cases")
    records, conflicts, audits, differences = [], [], [], []
    all_pred = []
    scenarios = []
    with ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context("spawn")) as pool:
        jobs = {}
        for name, (meta, excluded, _, _) in grid.items():
            x = features[meta["channels"], meta["window_s"]]
            train = ~held & ~excluded
            key = meta["channels"], meta["window_s"], excluded.tobytes()
            if key in jobs:
                continue
            jobs[key] = {"1NN": nearest(x, y, train, held)}
            for seed in SEEDS:
                jobs[key][f"GRU_{seed}"] = pool.submit(fit_job, x, y, train, held, seed)
        for name, (meta, excluded, masks, checks) in grid.items():
            print(name, meta["n_train"], "training cases", flush=True)
            for r in checks:
                audits.append(dict(scenario=name, **r))
            train = ~held & ~excluded
            scenarios.append(dict(**meta, n_validation=200, n_test=200,
                                  **{f"train_{d}mm": int((train & (y == i)).sum())
                                     for i, d in enumerate(DIAMETERS)}))
            for i, row in enumerate(rows):
                record = {f:row[f] for f in ["case_id","segment_id","leak_location_id","group_id",
                                               "leak_diameter_mm","split"]}
                records.append(dict(scenario=name, **record, included=int(not excluded[i])))
                if excluded[i]:
                    conflicts.append(dict(scenario=name, **record,
                                          **{f"matches_{j}":int(m[i]) for j,m in masks.items()}))
            key = meta["channels"], meta["window_s"], excluded.tobytes()
            preds = [dict(scenario=name, case_id=r["case_id"], split=r["split"],
                          segment=r["segment_id"], true_mm=r["leak_diameter_mm"]) for r in held_rows]
            for col, job in jobs[key].items():
                pred = job if col == "1NN" else job.result()
                for r, v in zip(preds, pred, strict=True):
                    r[col] = DIAMETERS[v]
                    if meta["selection"] == "original":
                        orig = reference[r["case_id"]]
                        require(r["split"] == orig["split"] and r["true_mm"] == orig["true_mm"],
                                "Archived targets differ")
                        if str(r[col]) != orig[col]:
                            differences.append((r["case_id"], col, orig[col], r[col]))
                check = [(int(r["true_mm"]), r[col]) for r in preds if r["split"] == "test"]
                f1 = np.mean([2*sum(a == d and b == d for a,b in check) /
                              (sum(a == d for a,b in check)+sum(b == d for a,b in check))
                              for d in DIAMETERS])
                print(col, sum(a == b for a,b in check), "test correct,", f1, "macro F1", flush=True)
            all_pred.extend(preds)
    write(out/"predictions.csv", all_pred)
    write(out/"membership.csv", records)
    write(out/"excluded.csv", conflicts)
    write(out/"overlap.csv", audits)
    write(out/"scenarios.csv", scenarios)
    config = dict(archive_sha256=ZIP_HASH, inputs_lf_sha256=PINS,
                  code_lf_sha256={k:hash_lf(BASE/k) for k in ("protocol.py","run.py")},
                  python=sys.version.split()[0], torch=str(torch.__version__), numpy=np.__version__,
                  scipy=scipy.__version__, seeds=list(SEEDS), threads_per_fit=1, device="cpu",
                  n_unique_scenarios=len(jobs), fitted_grus=len(jobs)*len(SEEDS),
                  replay_compared=len(reference)*4, replay_differences=differences)
    (out/"config.json").write_text(json.dumps(config, indent=2)+"\n",encoding="utf-8")
    print("Archive comparison:", len(differences), "of", len(reference)*4, "differ.",flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--workers",type=int,default=1,help="Concurrent one-thread CPU fits")
    args = parser.parse_args()
    calculate(args.project, args.output, args.workers)

