"""Rebuild the candidate in a clean directory and check it against the reference run."""
import argparse
import json
from pathlib import Path

from check import verify
from overlap import posthoc
from peak_pairs import compare_peaks
from prepare import HERE, check, run as prepare
from run import run as evaluate

ROOT = HERE.parent


def compare(target, reference):
    # CSV text may be checked out with different line endings. Check all records.
    left = target.read_text(encoding="utf-8-sig")
    right = reference.read_text(encoding="utf-8-sig")
    if left != right:
        if target.suffix == ".json":
            a, b = json.loads(left), json.loads(right)
            for k in ("numpy", "python", "torch", "scipy"):
                if a.get(k) != b.get(k):
                    print("Runtime difference:", k, a.get(k), b.get(k))
                    a.pop(k, None)
                    b.pop(k, None)
            check(a == b, f"configuration mismatch: {reference.name}")
        else:
            for i, (a, b) in enumerate(zip(left.splitlines(), right.splitlines(), strict=True), 1):
                check(a == b, f"output mismatch: {reference.name}, row {i}. Check software and CPU.")
            check(left.strip() == right.strip(), reference.name)


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("output", type=Path)
    a.add_argument("--archive", type=Path, default=ROOT / "管道工况数据集.zip")
    args = a.parse_args()
    out = args.output.resolve()
    check(not out.exists() or (out.is_dir() and not any(out.iterdir())),
          "Choose a new or empty output directory to preserve existing files.")
    index, results = out / "metadata", out / "results"
    prepare(args.archive, index)
    for name in ("manifest.csv", "flags.csv", "split.csv", "audit.json"):
        compare(index / name, ROOT / "metadata" / name)
    evaluate(args.archive, index, results / "development")
    evaluate(args.archive, index, results / "fixed", test=True)
    verify(index, results)
    posthoc(args.archive, index, results)
    compare_peaks(args.archive, index, results)
    files = [p.relative_to(ROOT / "results") for p in (ROOT / "results").rglob("*")
             if p.suffix in {".json", ".csv"}]
    for f in files:
        compare(results / f, ROOT / "results" / f)
    print(f"All four metadata outputs and {len(files)} result files match the reference.")
    print("Sensor reference tables are supplied separately and not regenerated.")


if __name__ == "__main__":
    main()
