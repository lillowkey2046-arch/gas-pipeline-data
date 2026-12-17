"""Optional internal check using the previously audited station-free cumulative-length column."""
import argparse
import csv
from decimal import Decimal
from pathlib import Path
import random


def main(source, dest):
    with source.open(encoding="utf-8-sig", newline="") as f:
        records = [r for r in csv.DictReader(f) if int(r["base_cases"]) > 0]
    records.sort(key=lambda r:tuple(int(x[1:]) for x in r["location"].split("/")))
    positions = {r["location"]: Decimal(r["cum_pipe_km"]) for r in records}
    keys = list(dict.fromkeys(positions.values()))
    if len(records) != 168 or len(positions) != 168 or len(keys) != 137:
        raise ValueError("The internal mapping differs from the version used for this comparison.")
    random.Random(20261218).shuffle(keys)
    labels = {km:f"G{i:03d}" for i,km in enumerate(keys,1)}
    with dest.open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(["leak_location_id","group_id"])
        for loc,km in positions.items():
            w.writerow((loc,labels[km]))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source_csv",type=Path)
    p.add_argument("output_csv",type=Path)
    args=p.parse_args()
    main(args.source_csv,args.output_csv)

