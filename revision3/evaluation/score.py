"""Recount every archived prediction without loading model weights or the data archive."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
from statistics import mean, stdev

DIAMETERS = (25, 50, 100, 150, 200, 300, 400, 600)
COLUMNS = ("1NN", "GRU_11", "GRU_23", "GRU_47")


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with path.open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def ensure(test, msg):
    if not test:
        raise ValueError(msg)


def counts(rows, key):
    c = Counter((int(r["true_mm"]), int(r[key])) for r in rows)
    total = sum(c.values())
    right = sum(c[d, d] for d in DIAMETERS)
    pairs = []
    for d in DIAMETERS:
        n = sum(c[d, i] for i in DIAMETERS)
        n_pred = sum(c[i, d] for i in DIAMETERS)
        ensure(n > 0, "Absent true diameter")
        pairs.append(dict(true_mm=d, n=n, predicted_n=n_pred, recall=c[d, d]/n,
                          f1=2*c[d,d]/(n+n_pred),
                          **{f"pred_{k}mm":c[d,k] for k in DIAMETERS}))
    return dict(n=total, correct=right, accuracy=right/total, macro_f1=mean(p["f1"] for p in pairs)), pairs


def summarize(raw, dest):
    ensure(not dest.exists(), "Choose a fresh directory")
    records = read(raw/"predictions.csv")
    scenarios = read(raw/"scenarios.csv")
    membership = read(raw/"membership.csv")
    config = json.loads((raw/"config.json").read_text(encoding="utf-8"))
    ensure(config["seeds"] == [11,23,47], "Wrong seed set")
    ensure(len(scenarios) == len({r["scenario"] for r in scenarios}) == 10, "Unexpected grid size")
    ensure(len(records) == len(scenarios)*400 and len(membership) == len(scenarios)*1344,
           "Unexpected row counts")
    runs, summary, segments, confusion = [], [], [], []
    canonical = {}
    for s in scenarios:
        m = {k:s[k] for k in ("scenario","selection","channels","window_s","n_train")}
        name = s["scenario"]
        members = [r for r in membership if r["scenario"] == name]
        train = [r for r in members if r["split"] == "train" and r["included"] == "1"]
        ensure(len(members) == len({r["case_id"] for r in members}) == 1344 and len(train) == int(s["n_train"]),
               "Wrong membership or duplicate rows")
        ensure(all(sum(int(r["leak_diameter_mm"]) == d for r in train) == int(s[f"train_{d}mm"])
                   for d in DIAMETERS), "Training labels mismatch")
        for subset in ("validation","test"):
            sub = [r for r in records if r["scenario"] == name and r["split"] == subset]
            observed = {r["case_id"]:(r["segment"],r["true_mm"]) for r in sub}
            expected = {r["case_id"]:(r["segment_id"],r["leak_diameter_mm"]) for r in members
                        if r["split"] == subset and r["included"] == "1"}
            ensure(len(sub) == len(expected) == len(observed) == 200 and observed == expected
                   and observed == canonical.setdefault(subset, observed), "Evaluation cohort changed")
            ensure(Counter(int(r["true_mm"]) for r in sub) == {d:25 for d in DIAMETERS}, "Unexpected labels")
            for col in COLUMNS:
                ensure(all(int(r[col]) in DIAMETERS for r in sub), "Unknown prediction")
                model, _, seed = col.partition("_")
                key = dict(**m, subset=subset, model=model, seed=seed)
                result, detail = counts(sub, col)
                runs.append(dict(**key, **result))
                confusion.extend(dict(**key, **r) for r in detail)
                for seg in sorted(set(r["segment"] for r in sub), key=lambda v:int(v[1:])):
                    subset_result, _ = counts([r for r in sub if r["segment"] == seg], col)
                    segments.append(dict(**key, segment=seg, **subset_result))
            for model in ("1NN","GRU"):
                a = [r for r in runs if r["scenario"] == name and r["subset"] == subset and r["model"] == model]
                data = dict(**m, subset=subset, model=model, n=200, runs=len(a))
                for key in ("accuracy", "macro_f1"):
                    v = [r[key] for r in a]
                    data[key] = mean(v)
                    data[key+"_sd"] = stdev(v) if len(v) > 1 else ""
                summary.append(data)
    dest.mkdir(parents=True)
    for stem, metrics in (("summary",summary),("runs",runs),("by_segment",segments),("confusion",confusion)):
        write(dest/(stem+".csv"), metrics)
    print(f"Scored {len(records)} case-scenario pairs, {len(runs)} metrics rows and {len(confusion)} confusion rows.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw",type=Path)
    p.add_argument("scores",type=Path)
    args = p.parse_args()
    summarize(args.raw,args.scores)

