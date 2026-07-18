"""Turn WHO STEPS microdata into an Aso long-format training CSV.

WHO STEPS surveys (https://extranet.who.int/ncdsmicrodata/index.php/catalog/STEPS)
are the best *African* source we have for directly-measured body girths: every
Step-2 file carries standing height, weight, waist circumference and (in the
expanded module) hip circumference, plus age and sex. Countries with public-use
files include Benin 2015, Kenya 2015, Tanzania 2012, Ethiopia 2015, Malawi,
Mozambique, Eswatini, Togo, Zambia and more.

Only two of our slugs come out of STEPS - ``waist`` and ``hip`` - but those are
exactly the circumferences the deterministic formula is weakest at, and the two
where African body shape (a larger waist-to-hip drop) diverges most from the
US-military ANSUR sample. Height / weight / age ride along as the model features.

STEPS already stores everything in metric (cm / kg / years), so unlike ANSUR
there is no unit scaling - we only detect the right columns, normalise sex codes,
drop implausible values and outliers, then emit:

    gender,height_cm,weight_kg,age,slug,value_cm

Access note
-----------
STEPS microdata is free but gated: create an account on the WHO NCD microdata
repository, open the country study, request access on the *Get Microdata* tab
(state a purpose), then download the CSV/Stata export. Drop the file anywhere
and point ``--input`` at it. See docs/MODEL_TRAINING.md for the step-by-step.

Usage
-----
    # one country
    python -m app.training.prepare_steps \
        --input  data/raw/steps/benin_2015.csv \
        --output data/steps_measurements.csv

    # several countries at once (repeat --input or pass a folder)
    python -m app.training.prepare_steps \
        --input data/raw/steps/benin_2015.csv \
        --input data/raw/steps/kenya_2015.csv \
        --input data/raw/steps \
        --output data/steps_measurements.csv

CSV files are read with the stdlib. Stata ``.dta`` and SPSS ``.sav`` exports are
supported too, but only if ``pandas`` (and ``pyreadstat`` for ``.sav``) are
installed - the loader raises a clear message otherwise.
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
    return _HEADER_CLEAN.sub("_", str(name).strip().lower()).strip("_")


# ---------------------------------------------------------------------------
# Column detection
#
# STEPS instrument codes change between versions (v3.1 used m1/m2/m3, v3.2 uses
# m11/m12/m14/m15) and many national files add prefixes or spell the label out.
# We try the standard codes first, then generic label fallbacks. Detection is
# order-sensitive: the first alias present in the header wins.
# ---------------------------------------------------------------------------

_COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    # feature: standing height (cm)
    "height": ("m11", "m1", "height", "heightcm", "stature"),
    # feature: body weight (kg)
    "weight": ("m12", "m2", "weight", "weightkg"),
    # target slug: waist circumference (cm)
    "waist": ("m14", "m3", "waist", "waistc", "waistcircumference"),
    # target slug: hip circumference (cm)
    "hip": ("m15", "hip", "hipc", "hipcircumference"),
    # demographic: sex / gender
    "sex": ("c1", "sex", "sex1", "gender", "q_sex"),
    # demographic: age in years
    "age": ("c3", "c4", "age", "age1", "ageyears", "q_age"),
}

# Plausibility windows (cm / kg / years) mirroring the WHO `stepssurvey` cleaner.
# Out-of-range values are treated as missing, not clipped.
_PLAUSIBLE: dict[str, tuple[float, float]] = {
    "height": (100.0, 250.0),
    "weight": (20.0, 300.0),
    "waist": (40.0, 200.0),
    "hip": (50.0, 200.0),
    "age": (10.0, 120.0),
}

# Which detected fields become long-format target slugs (feature columns are
# height/weight/age; everything else here is a measurement we can train on).
_TARGET_SLUGS = ("waist", "hip")


def _detect_columns(header: list[str]) -> dict[str, str]:
    """Map each logical field to the actual (normalised) column name present."""

    present = set(header)
    resolved: dict[str, str] = {}

    for field, aliases in _COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in present:
                resolved[field] = alias
                break

    return resolved


# ---------------------------------------------------------------------------
# Value parsing
# ---------------------------------------------------------------------------


def _to_float(cell) -> float | None:
    if cell is None:
        return None

    text = str(cell).strip()

    if not text or text.lower() in {"na", "nan", "none", ".", "null"}:
        return None

    try:
        return float(text)
    except ValueError:
        return None


def _normalise_sex(cell) -> str | None:
    """WHO codes sex as 1=male, 2=female; some files store text. Return canonical."""

    if cell is None:
        return None

    text = str(cell).strip().lower()

    if text in {"1", "1.0", "m", "male"}:
        return "male"

    if text in {"2", "2.0", "f", "female"}:
        return "female"

    return None


def _in_range(field: str, value: float) -> bool:
    lo, hi = _PLAUSIBLE.get(field, (float("-inf"), float("inf")))

    return lo <= value <= hi


# ---------------------------------------------------------------------------
# File loading (CSV native; DTA/SAV via optional pandas)
# ---------------------------------------------------------------------------


def _read_csv(path: str) -> tuple[list[str], list[dict[str, str]]]:
    with open(path, newline="", encoding="utf-8", errors="replace") as fh:
        reader = csv.reader(fh)
        raw_header = next(reader)
        header = [_norm(col) for col in raw_header]

        rows = [
            {header[i]: (row[i] if i < len(row) else "") for i in range(len(header))}
            for row in reader
            if row
        ]

    return header, rows


def _read_via_pandas(path: str) -> tuple[list[str], list[dict]]:
    try:
        import pandas as pd
    except ImportError as exc:  # pragma: no cover
        raise SystemExit(
            f"Reading {os.path.basename(path)} needs pandas. Either install it "
            "(`pip install pandas pyreadstat`) or export the STEPS file to CSV "
            "from the WHO repository and pass the .csv instead."
        ) from exc

    ext = os.path.splitext(path)[1].lower()

    if ext == ".dta":
        frame = pd.read_stata(path, convert_categoricals=False)
    elif ext == ".sav":
        frame = pd.read_spss(path, convert_categoricals=False)
    else:  # pragma: no cover
        raise SystemExit(f"Unsupported file type for pandas loader: {ext}")

    frame.columns = [_norm(c) for c in frame.columns]
    header = list(frame.columns)
    rows = frame.to_dict(orient="records")

    return header, rows


def _load_file(path: str) -> tuple[list[str], list[dict]]:
    ext = os.path.splitext(path)[1].lower()

    if ext in {".csv", ".txt", ""}:
        return _read_csv(path)

    if ext in {".dta", ".sav"}:
        return _read_via_pandas(path)

    raise SystemExit(f"Don't know how to read {path} (extension {ext!r}).")


def _expand_inputs(inputs: list[str]) -> list[str]:
    """Turn --input entries (files or folders) into a flat list of data files."""

    files: list[str] = []

    for entry in inputs:
        if os.path.isdir(entry):
            for name in sorted(os.listdir(entry)):
                if os.path.splitext(name)[1].lower() in {".csv", ".dta", ".sav", ".txt"}:
                    files.append(os.path.join(entry, name))
        elif os.path.isfile(entry):
            files.append(entry)
        else:
            print(f"  !! skipping missing path: {entry}")

    return files


# ---------------------------------------------------------------------------
# Outlier trimming (per gender/slug, matches prepare_ansur.py)
# ---------------------------------------------------------------------------


def _drop_outliers(values: list[tuple[dict, float]], sigma: float = 4.0):
    if len(values) < 20:
        return values

    xs = [v for _, v in values]
    mean = statistics.mean(xs)
    stdev = statistics.pstdev(xs) or 1.0

    lo, hi = mean - sigma * stdev, mean + sigma * stdev

    return [(rec, v) for rec, v in values if lo <= v <= hi]


# ---------------------------------------------------------------------------
# Core preparation
# ---------------------------------------------------------------------------


def _prepare_file(path: str) -> list[dict]:
    header, rows = _load_file(path)
    cols = _detect_columns(header)

    missing_features = [f for f in ("height", "weight", "sex", "age") if f not in cols]
    if missing_features:
        print(
            f"  !! {os.path.basename(path)}: missing {missing_features} "
            f"(detected: {cols or 'nothing'}) - skipping file"
        )
        return []

    available_targets = [s for s in _TARGET_SLUGS if s in cols]
    if not available_targets:
        print(
            f"  !! {os.path.basename(path)}: no waist/hip column detected "
            f"(detected: {cols}) - skipping file"
        )
        return []

    per_slug: dict[str, list[tuple[dict, float]]] = defaultdict(list)

    for record in rows:
        gender = _normalise_sex(record.get(cols["sex"]))
        height = _to_float(record.get(cols["height"]))
        weight = _to_float(record.get(cols["weight"]))
        age = _to_float(record.get(cols["age"]))

        if gender is None or height is None or weight is None or age is None:
            continue

        if not (_in_range("height", height) and _in_range("weight", weight) and _in_range("age", age)):
            continue

        demo = {
            "gender": gender,
            "height_cm": round(height, 1),
            "weight_kg": round(weight, 1),
            "age": int(round(age)),
        }

        for slug in available_targets:
            value = _to_float(record.get(cols[slug]))

            if value is None or not _in_range(slug, value):
                continue

            per_slug[f"{gender}:{slug}"].append((demo, value))

    prepared: list[dict] = []
    summary: list[tuple[str, int, int, float, float]] = []

    for key, values in per_slug.items():
        gender, slug = key.split(":", 1)
        kept = _drop_outliers(values)

        for demo, value_cm in kept:
            prepared.append({**demo, "slug": slug, "value_cm": round(value_cm, 2)})

        xs = [v for _, v in values]
        summary.append(
            (
                key,
                len(kept),
                len(values) - len(kept),
                statistics.mean(xs) if xs else 0.0,
                statistics.pstdev(xs) if len(xs) > 1 else 0.0,
            )
        )

    print(f"\n[{os.path.basename(path)}] detected columns: {cols}")
    for key, n_kept, drop, mean, sd in sorted(summary):
        print(f"  {key:18s}  n={n_kept:5d}  drop={drop:3d}  mean={mean:6.2f}cm  sd={sd:5.2f}")

    return prepared


def prepare(inputs: list[str], output_path: str) -> None:
    files = _expand_inputs(inputs)

    if not files:
        raise SystemExit("No input files found. Check --input paths.")

    print(f"Preparing {len(files)} STEPS file(s):")
    for f in files:
        print(f"  - {f}")

    rows: list[dict] = []
    for path in files:
        rows.extend(_prepare_file(path))

    if not rows:
        raise SystemExit(
            "No usable rows produced. Confirm the files are Step-2 physical-measure "
            "exports with height/weight/waist columns (m11/m12/m14 or m1/m2/m3)."
        )

    os.makedirs(os.path.dirname(os.path.abspath(output_path)) or ".", exist_ok=True)

    with open(output_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["gender", "height_cm", "weight_kg", "age", "slug", "value_cm"]
        )
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nWrote {len(rows):,} rows to {output_path}")
    print(
        "Combine with the ANSUR CSV before training, e.g.:\n"
        "  python -m app.training.merge_csvs "
        "--input data/measurements.csv --input data/steps_measurements.csv "
        "--output data/measurements_all.csv"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare WHO STEPS microdata for training.")
    parser.add_argument(
        "--input",
        action="append",
        required=True,
        help="STEPS data file or folder. Repeat for multiple countries.",
    )
    parser.add_argument("--output", required=True, help="Where to write the long-format CSV.")
    args = parser.parse_args()

    prepare(args.input, args.output)


if __name__ == "__main__":
    main()
