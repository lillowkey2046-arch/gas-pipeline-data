"""Recalculate metrics from predictions. Check signal coverage and partition integrity."""
import argparse
from collections import Counter, defaultdict
from math import isclose
from pathlib import Path
from statistics import mean, stdev

from prepare import DIAMETERS, HERE, check, read, write
from run import NETWORKS, SEEDS, load_index


def independent_score(records, key):
    true = Counter(int(r["true_mm"]) for r in records)
    pred = Counter(int(r[key]) for r in records)
    tp = Counter(int(r[key]) for r in records if r["true_mm"] == r[key])
    check(set(pred) <= set(DIAMETERS) and set(true) == set(DIAMETERS), "invalid labels")
    f1 = mean(2 * tp[d] / (true[d] + pred[d]) for d in DIAMETERS)
    return sum(tp.values()), sum(tp.values()) / len(records), f1


def validate_scores(out, index, test):
    predictions = read(out / "predictions.csv")
    expected = {r["case_id"]: r for r in index if r["split"] == "validation" or
                (test and r["split"] == "test")}
    check(len(predictions) == len(expected) and {r["case_id"] for r in predictions} ==
          set(expected), "prediction cohort")
    for pred in predictions:
        source = expected[pred["case_id"]]
        check((pred["split"], pred["segment"], pred["true_mm"], int(pred["flat"])) ==
              (source["split"], source["segment_id"], source["leak_diameter_mm"],
               source["flat"]), "metadata mismatch")
    entries = read(out / "runs.csv")
    segments = read(out / "by_segment.csv")
    confusion = read(out / "confusion.csv")
    summary = read(out / "summary.csv")
    models = {("Peak", ""), ("1NN", "")} | {(m, str(t)) for m in NETWORKS for t in SEEDS}
    subsets = ["validation", "test", "test_nonflat"] if test else ["validation"]
    check(len(entries) == len(subsets)*len(models), "missing runs")
    check(len(summary) == len(subsets)*5, "summary size")
    check(len(segments) == (1 + int(test))*len(models)*5, "segment count")
    check(len(confusion) == (1 + int(test))*len(models)*8, "confusion matrix size")
    for subset in subsets:
        sub = [r for r in predictions if r["split"] == subset.split("_")[0] and
               (subset != "test_nonflat" or not int(r["flat"]))]
        rows = [r for r in entries if r["subset"] == subset]
        check({(r["model"], r["seed"]) for r in rows} == models, "run list")
        for r in rows:
            key = r["model"] + ("_" + r["seed"] if r["seed"] else "")
            def matching(row):
                return all(row[k] == r[k] for k in ("model", "seed", "subset"))
            def compare(row, records):
                good, acc, f1 = independent_score(records, key)
                check(int(row["n"]) == len(records) and int(row["correct"]) == good and
                      isclose(float(row["accuracy"]), acc, abs_tol=1e-12) and
                      isclose(float(row["macro_f1"]), f1, abs_tol=1e-12), (subset, key))
            compare(r, sub)
            if subset == "test_nonflat":
                continue
            if subset == "test":
                check(len({a[key] for a in sub if int(a["flat"])}) == 1, "flat pair disagreement")
            segment_rows = [z for z in segments if matching(z)]
            check({z["segment"] for z in segment_rows} == {a["segment"] for a in sub}, "segment IDs")
            for z in segment_rows:
                compare(z, [a for a in sub if a["segment"] == z["segment"]])
            matrix = [z for z in confusion if matching(z)]
            check(sorted(int(z["true_mm"]) for z in matrix) == DIAMETERS, "matrix labels")
            for z in matrix:
                counts = Counter(a[key] for a in sub if a["true_mm"] == z["true_mm"])
                check(all(int(z[f"pred_{d}"]) == counts[str(d)] for d in DIAMETERS) and
                      int(z["n"]) == 25 and isclose(float(z["recall"]), counts[z["true_mm"]] / 25),
                      "confusion or recall mismatch")
        for s in (v for v in summary if v["subset"] == subset):
            rr = [r for r in rows if r["model"] == s["model"]]
            check(len(rr) == int(s["runs"]) and int(s["n"]) == len(sub), "summary n")
            for fld in ("accuracy", "macro_f1"):
                values = [float(z[fld]) for z in rr]
                check(isclose(float(s[fld]), mean(values)), "summary average")
                if len(values) > 1:
                    check(isclose(float(s[fld + "_sd"]), stdev(values)), "summary spread")
    return [p for p in predictions if p["split"] == "validation"]


def coverage(index, output):
    rows = [r for r in read(index / "manifest.csv") if r["leak_group"] == "base"]
    table = []
    for w in [20, 60, 260]:
        for d in DIAMETERS:
            records = [r for r in rows if int(r["leak_diameter_mm"]) == d]
            peaks = [float(r[f"peak{w}_kpa"]) for r in records]
            reached = sum(v >= 1 for v in peaks)
            by_time = sum(r["first_1kpa_delay_s"] != "" and float(r["first_1kpa_delay_s"]) <= w
                          for r in records)
            check(reached == by_time and len(records) == 168, "coverage")
            table.append(dict(window_s=w, diameter_mm=d, n=len(peaks), reached_1kpa=reached,
                              fraction=reached/len(peaks)))
    write(output / "coverage.csv", table)


def verify(folder, out):
    index = load_index(folder)
    dev = validate_scores(out / "development", index, False)
    valid = validate_scores(out / "fixed", index, True)
    check(dev == valid, "validation predictions changed between the two modes")
    for name in ("Peak", "1NN"):
        rows = [r for r in read(out / "development" / "train_loso.csv") if r["model"] == name]
        counts = Counter(r["segment_id"] for r in index if r["split"] == "train")
        check(len(rows) == 24 and {r["segment"]: int(r["n"]) for r in rows} == counts, "LOSO")
    coverage(folder, out)
    print("Verified predictions, run summaries, segment scores, per-class confusion and coverage.")


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("results", type=Path)
    a.add_argument("--index", type=Path, default=HERE.parent / "metadata")
    args = a.parse_args()
    verify(args.index, args.results)
