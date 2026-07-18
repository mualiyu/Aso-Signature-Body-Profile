"""Concatenate several long-format measurement CSVs into one training file.

Each preparer (``prepare_ansur``, ``prepare_steps``, future ``prepare_submissions``)
writes the same six-column long format:

    gender,height_cm,weight_kg,age,slug,value_cm

The trainer (``train_v2``) reads a single ``--input``. This helper stitches any
number of prepared CSVs together so you can train on ANSUR + STEPS + captured Aso
customers at once, and prints a per-source, per-(gender, slug) row tally so you can
see which dataset is contributing what.

Usage
-----
    python -m app.training.merge_csvs \
        --input data/measurements.csv \
        --input data/steps_measurements.csv \
        --output data/measurements_all.csv
"""

from __future__ import annotations

import argparse
import csv
import os
from collections import defaultdict

_FIELDS = ["gender", "height_cm", "weight_kg", "age", "slug", "value_cm"]


def merge(inputs: list[str], output_path: str) -> None:
    missing = [p for p in inputs if not os.path.isfile(p)]
    if missing:
        raise SystemExit(f"Missing input file(s): {missing}")

    all_rows: list[dict] = []
    per_source: dict[str, dict[str, int]] = {}

    for path in inputs:
        with open(path, newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)

            if reader.fieldnames is None or set(_FIELDS) - set(reader.fieldnames):
                raise SystemExit(
                    f"{path} is not in the expected long format. "
                    f"Need columns {_FIELDS}, got {reader.fieldnames}."
                )

            counts: dict[str, int] = defaultdict(int)
            for row in reader:
                all_rows.append({k: row[k] for k in _FIELDS})
                counts[f"{row['gender']}:{row['slug']}"] += 1

            per_source[os.path.basename(path)] = dict(counts)

    if not all_rows:
        raise SystemExit("No rows found across inputs.")

    os.makedirs(os.path.dirname(os.path.abspath(output_path)) or ".", exist_ok=True)

    with open(output_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=_FIELDS)
        writer.writeheader()
        writer.writerows(all_rows)

    print("Row contributions by source (gender:slug -> n):")
    for source, counts in per_source.items():
        total = sum(counts.values())
        print(f"\n  {source}  ({total:,} rows)")
        for key in sorted(counts):
            print(f"    {key:20s} {counts[key]:6d}")

    print(f"\nWrote {len(all_rows):,} combined rows to {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Merge long-format measurement CSVs.")
    parser.add_argument("--input", action="append", required=True, help="Long-format CSV. Repeat.")
    parser.add_argument("--output", required=True, help="Combined CSV output path.")
    args = parser.parse_args()

    merge(args.input, args.output)


if __name__ == "__main__":
    main()
