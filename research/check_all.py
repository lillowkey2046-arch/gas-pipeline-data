"""Rebuild the frozen benchmark and both supplemental analyses into a new directory."""

from pathlib import Path
import argparse
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(script, *args):
    print("Running", script, flush=True)
    subprocess.run([sys.executable, str(ROOT / script), *map(str, args)], cwd=ROOT, check=True)


def check_all(out):
    out.mkdir(exist_ok=False, parents=True)
    run("release/verify.py")
    run("examples/quickstart.py")
    run("examples/quickstart.py", "--predict")
    run("benchmark/test_protocol.py")
    run("benchmark/reproduce.py", out / "benchmark")
    run("research/reproduction/audit_predictions.py", ROOT, "--tables", out / "benchmark")
    for group, name in [("characterization", "analyze"), ("sensitivity", "evaluate")]:
        run(f"research/{group}/{name}.py", out / group)
        expected = ROOT / "research" / group / "tables"
        tables = sorted(p.name for p in expected.glob("*.csv"))
        if not tables or tables != sorted(p.name for p in (out / group).glob("*.csv")):
            raise ValueError(f"Table inventory mismatch in {group}")
        for table in tables:
            if (expected / table).read_bytes() != (out / group / table).read_bytes():
                raise ValueError(
                    f"Byte difference in {group}/{table}. Inspect output and software versions."
                )
        print(f"Verified {len(tables)} regenerated {group} tables.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="New output directory")
    check_all(parser.parse_args().out.resolve())
