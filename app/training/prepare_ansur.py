"""Turn the raw ANSUR II CSVs into an Aso long-format training CSV.

The two ANSUR II public files are wide (~108 columns) and use millimetres for
lengths, kilograms for weight and years for age. This script:

- normalises the header names to `lowercase_snake_case`,
- maps a handful of columns to Aso measurement slugs,
- converts everything to metric centimetres,
- filters outliers (>4 sigma per gender/slug),
- writes one long-format row per (subject, slug):

    gender,height_cm,weight_kg,age,slug,value_cm

Usage:

    python -m app.training.prepare_ansur \
        --male   data/raw/ANSURIIMALEPublic.csv \
        --female data/raw/ANSURIIFEMALEPublic.csv \
        --output data/measurements.csv

Only slugs that ANSUR directly measures end up in the CSV. Slugs without a good
column mapping (top_length / kaftan length, dress_length, round_knee, ...) are intentionally
omitted - the serving code falls back to the formula for those, which is exactly
what we want.
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import statistics
from collections import defaultdict


# ---------------------------------------------------------------------------
# Header normalisation
# ---------------------------------------------------------------------------

_HEADER_CLEAN = re.compile(r"[^a-z0-9]+")


def _norm(name: str) -> str:
    return _HEADER_CLEAN.sub("_", name.strip().lower()).strip("_")


# ---------------------------------------------------------------------------
# Column mapping. Each entry is either:
#   ("direct", "ansur_col")                       -> mm value / 10 -> cm
#   ("difference", "col_a", "col_b")              -> (a - b) / 10  -> cm
# Values are read as floats; missing/blank/<=0 cells cause the row to be skipped
# for that slug.
# ---------------------------------------------------------------------------

# Shared mappings that apply to both male and female. Female overrides / adds
# below.
_SHARED_MAP: dict[str, tuple] = {
    "neck":           ("direct", "neckcircumferencebase"),
    "chest":          ("direct", "chestcircumference"),
    "waist":          ("direct", "waistcircumference"),
    "hip":            ("direct", "buttockcircumference"),
    "shoulder":       ("direct", "biacromialbreadth"),
    "round_sleeve":   ("direct", "bicepscircumferenceflexed"),
    "thighs_laps":    ("direct", "thighcircumference"),
    "sleeve_length":  ("direct", "sleeveoutseam"),
    "trouser_length": ("difference", "waistheightomphalion", "lateralmalleolusheight"),
}

# Female block also serves `bust` from chest circumference (Aso alias).
_FEMALE_EXTRA: dict[str, tuple] = {
    "bust": ("direct", "chestcircumference"),
}


# ---------------------------------------------------------------------------
# Demographic column resolvers (case-normalised)
# ---------------------------------------------------------------------------

# ANSUR II integer-scales lengths and weights for precision:
#   `stature`  is height in millimetres (integer).
#   `weightkg` is weight in kg times 10  (integer -- e.g. 815 -> 81.5 kg).
# Both are converted to metric floats in `_prepare_file` below.
_HEIGHT_COL = "stature"        # tenths of mm? no -- millimetres
_WEIGHT_COL = "weightkg"       # kg * 10
_AGE_COL = "age"               # years


def _read_rows(path: str) -> tuple[list[str], list[dict[str, str]]]:
    with open(path, newline="", encoding="utf-8", errors="replace") as fh:
        reader = csv.reader(fh)
        raw_header = next(reader)
        header = [_norm(col) for col in raw_header]

        rows: list[dict[str, str]] = []

        for row in reader:
            if not row:
                continue

            record = {header[i]: row[i] if i < len(row) else "" for i in range(len(header))}
            rows.append(record)

    return header, rows


def _to_float(cell: str) -> float | None:
    if cell is None:
        return None

    cell = cell.strip()

    if not cell:
        return None

    try:
        return float(cell)
    except ValueError:
        return None


def _resolve_slug(record: dict[str, str], mapping: tuple) -> float | None:
    """Read the mm/cm value for one slug from a subject row, or None if unusable."""

    kind = mapping[0]

    if kind == "direct":
        _, col = mapping
        raw = _to_float(record.get(col, ""))

        return raw

    if kind == "difference":
        _, col_a, col_b = mapping
        a = _to_float(record.get(col_a, ""))
        b = _to_float(record.get(col_b, ""))

        if a is None or b is None:
            return None

        return a - b

    raise ValueError(f"Unknown mapping kind: {kind}")


def _drop_outliers(values: list[tuple[dict, float]], sigma: float = 4.0) -> list[tuple[dict, float]]:
    """Keep rows whose value is within +/- `sigma` standard deviations."""

    if len(values) < 20:
        return values

    xs = [v for _, v in values]
    mean = statistics.mean(xs)
    stdev = statistics.pstdev(xs) or 1.0

    lo = mean - sigma * stdev
    hi = mean + sigma * stdev

    return [(rec, v) for rec, v in values if lo <= v <= hi]


def _prepare_file(path: str, gender: str, mapping: dict[str, tuple]) -> list[dict]:
    """Return one long-format record per (subject, slug)."""

    _, rows = _read_rows(path)

    prepared: list[dict] = []

    # Bucket per slug so we can compute per-slug outlier bounds first.
    per_slug: dict[str, list[tuple[dict, float]]] = defaultdict(list)

    for record in rows:
        height_mm = _to_float(record.get(_HEIGHT_COL, ""))
        weight_raw = _to_float(record.get(_WEIGHT_COL, ""))
        age = _to_float(record.get(_AGE_COL, ""))

        if not (height_mm and weight_raw and age):
            continue

        if height_mm <= 0 or weight_raw <= 0 or age <= 0:
            continue

        height_cm = height_mm / 10.0
        # ANSUR stores kg * 10 as an integer for precision.
        weight_kg = weight_raw / 10.0

        demo = {
            "gender": gender,
            "height_cm": round(height_cm, 1),
            "weight_kg": round(weight_kg, 1),
            "age": int(round(age)),
        }

        for slug, m in mapping.items():
            mm_or_delta = _resolve_slug(record, m)

            if mm_or_delta is None or mm_or_delta <= 0:
                continue

            per_slug[slug].append((demo, mm_or_delta / 10.0))  # -> cm

    dropped: dict[str, int] = {}

    for slug, values in per_slug.items():
        kept = _drop_outliers(values)
        dropped[slug] = len(values) - len(kept)

        for demo, value_cm in kept:
            prepared.append({**demo, "slug": slug, "value_cm": round(value_cm, 2)})

    _print_summary(gender, path, per_slug, dropped)

    return prepared


def _print_summary(gender: str, path: str, per_slug: dict, dropped: dict) -> None:
    print(f"\n[{gender}] {os.path.basename(path)}")

    for slug in sorted(per_slug):
        values = per_slug[slug]
        drop = dropped.get(slug, 0)
        n_kept = len(values) - drop

        xs = [v for _, v in values]
        mean = statistics.mean(xs) if xs else 0.0
        stdev = statistics.pstdev(xs) if len(xs) > 1 else 0.0

        print(f"  {slug:15s}  n={n_kept:5d}  drop={drop:3d}  mean={mean:6.2f}cm  sd={stdev:5.2f}")


def prepare(male_path: str, female_path: str, output_path: str) -> None:
    male_mapping = dict(_SHARED_MAP)
    female_mapping = {**_SHARED_MAP, **_FEMALE_EXTRA}

    rows: list[dict] = []
    rows.extend(_prepare_file(male_path, "male", male_mapping))
    rows.extend(_prepare_file(female_path, "female", female_mapping))

    if not rows:
        raise SystemExit("No rows produced. Check the input paths and column names.")

    os.makedirs(os.path.dirname(os.path.abspath(output_path)) or ".", exist_ok=True)

    with open(output_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["gender", "height_cm", "weight_kg", "age", "slug", "value_cm"]
        )
        writer.writeheader()

        for row in rows:
            writer.writerow(row)

    print(f"\nWrote {len(rows):,} rows to {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare ANSUR II CSVs for training.")
    parser.add_argument("--male", required=True, help="Path to ANSURIIMALEPublic.csv")
    parser.add_argument("--female", required=True, help="Path to ANSURIIFEMALEPublic.csv")
    parser.add_argument("--output", required=True, help="Where to write the long-format CSV.")
    args = parser.parse_args()

    prepare(args.male, args.female, args.output)


if __name__ == "__main__":
    main()
