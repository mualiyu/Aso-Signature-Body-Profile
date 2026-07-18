"""Turn DHS anthropometry recodes into a Nigerian population reference file.

The Demographic and Health Surveys (https://dhsprogram.com) are the largest
directly-measured height/weight sample for Nigeria - the Individual (women's)
Recode and Men's Recode carry each respondent's measured height, weight and age.
What DHS does *not* have is any tailoring circumference (no waist, hip, chest,
sleeve...), so it cannot contribute target rows to the trainer the way ANSUR and
STEPS do.

Its job here is different and just as important: it captures the real Nigerian
distribution of (gender, height, weight, age). We use that to

  * sanity-check that the ANSUR/STEPS training pool isn't shaped like a different
    population (covariate shift), and
  * optionally reweight training rows toward Nigerian body proportions later.

So this preparer emits a *reference* CSV - four columns, no ``slug``/``value_cm`` -
and prints distribution summaries by gender:

    gender,height_cm,weight_kg,age

DHS storage quirks handled here
-------------------------------
  * Women's Recode (IR file):  v012=age, v437=weight, v438=height.
  * Men's Recode  (MR file):  mv012=age, mv437=weight, mv438=height.
  * Height and weight are stored x10 with an implied decimal
    (e.g. 1580 -> 158.0 cm, 0545 -> 54.5 kg).
  * Codes >= 9994 are DHS "flagged / not measured / missing" sentinels and are
    dropped. Gender is taken from the file type (IR=female, MR=male) unless a
    sex column is present.

Access note
-----------
DHS microdata is free but gated: register a project at dhsprogram.com, request
the Nigeria "Standard DHS" Individual and Men's Recodes, and download the Stata
(``.dta``) or flat export once approved. See docs/MODEL_TRAINING.md.

Usage
-----
    python -m app.training.prepare_dhs \
        --women data/raw/dhs/NGIR7BFL.DTA \
        --men   data/raw/dhs/NGMR7BFL.DTA \
        --output data/dhs_reference.csv
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import statistics

_HEADER_CLEAN = re.compile(r"[^a-z0-9]+")


def _norm(name: str) -> str:
    return _HEADER_CLEAN.sub("_", str(name).strip().lower()).strip("_")


# Column aliases per logical field. Women's recode uses the bare `v...` codes,
# men's recode prefixes them with `m`. We try both plus a couple of spelled-out
# fallbacks for pre-exported CSVs.
_ALIASES: dict[str, tuple[str, ...]] = {
    "age": ("v012", "mv012", "age", "hv105"),
    "weight": ("v437", "mv437", "weight", "weightkg"),
    "height": ("v438", "mv438", "height", "heightcm"),
    "sex": ("v151", "mv151", "sex", "hv104"),
}

# DHS sentinel: any raw height/weight code at/above this is "not measured".
_DHS_MISSING = 9994

_PLAUSIBLE = {
    "height": (100.0, 250.0),
    "weight": (20.0, 300.0),
    "age": (10.0, 120.0),
}


def _detect(header: list[str]) -> dict[str, str]:
    present = set(header)
    resolved: dict[str, str] = {}

    for field, aliases in _ALIASES.items():
        for alias in aliases:
            if alias in present:
                resolved[field] = alias
                break

    return resolved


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


def _decode_measure(raw: float) -> float | None:
    """DHS stores height/weight x10 with sentinels >= 9994. Return cm/kg or None."""

    if raw >= _DHS_MISSING:
        return None

    return raw / 10.0


def _in_range(field: str, value: float) -> bool:
    lo, hi = _PLAUSIBLE.get(field, (float("-inf"), float("inf")))

    return lo <= value <= hi


def _read_any(path: str) -> tuple[list[str], list[dict]]:
    ext = os.path.splitext(path)[1].lower()

    if ext in {".csv", ".txt", ""}:
        with open(path, newline="", encoding="utf-8", errors="replace") as fh:
            reader = csv.reader(fh)
            header = [_norm(c) for c in next(reader)]
            rows = [
                {header[i]: (r[i] if i < len(r) else "") for i in range(len(header))}
                for r in reader
                if r
            ]

        return header, rows

    if ext in {".dta", ".sav"}:
        try:
            import pandas as pd
        except ImportError as exc:  # pragma: no cover
            raise SystemExit(
                f"Reading {os.path.basename(path)} needs pandas "
                "(`pip install pandas pyreadstat`), or export it to CSV first."
            ) from exc

        frame = pd.read_stata(path, convert_categoricals=False) if ext == ".dta" \
            else pd.read_spss(path, convert_categoricals=False)
        frame.columns = [_norm(c) for c in frame.columns]

        return list(frame.columns), frame.to_dict(orient="records")

    raise SystemExit(f"Don't know how to read {path} (extension {ext!r}).")


def _prepare_recode(path: str, default_gender: str) -> list[dict]:
    header, rows = _read_any(path)
    cols = _detect(header)

    if "height" not in cols or "weight" not in cols or "age" not in cols:
        print(
            f"  !! {os.path.basename(path)}: missing height/weight/age "
            f"(detected {cols}) - skipping"
        )
        return []

    out: list[dict] = []

    for record in rows:
        age = _to_float(record.get(cols["age"]))
        w_raw = _to_float(record.get(cols["weight"]))
        h_raw = _to_float(record.get(cols["height"]))

        if age is None or w_raw is None or h_raw is None:
            continue

        weight = _decode_measure(w_raw)
        height = _decode_measure(h_raw)

        if weight is None or height is None:
            continue

        if not (_in_range("height", height) and _in_range("weight", weight) and _in_range("age", age)):
            continue

        out.append(
            {
                "gender": default_gender,
                "height_cm": round(height, 1),
                "weight_kg": round(weight, 1),
                "age": int(round(age)),
            }
        )

    _summary(path, default_gender, out)

    return out


def _summary(path: str, gender: str, rows: list[dict]) -> None:
    if not rows:
        print(f"  [{gender}] {os.path.basename(path)}: 0 usable rows")
        return

    heights = [r["height_cm"] for r in rows]
    weights = [r["weight_kg"] for r in rows]
    ages = [r["age"] for r in rows]

    def _stat(xs):
        return statistics.mean(xs), statistics.pstdev(xs) if len(xs) > 1 else 0.0

    hm, hs = _stat(heights)
    wm, ws = _stat(weights)
    am, as_ = _stat(ages)

    print(f"  [{gender}] {os.path.basename(path)}: n={len(rows):,}")
    print(f"     height  mean={hm:6.1f}cm  sd={hs:4.1f}")
    print(f"     weight  mean={wm:6.1f}kg  sd={ws:4.1f}")
    print(f"     age     mean={am:6.1f}yr  sd={as_:4.1f}")


def prepare(women_path: str | None, men_path: str | None, output_path: str) -> None:
    rows: list[dict] = []

    print("Preparing DHS reference:")

    if women_path:
        rows.extend(_prepare_recode(women_path, "female"))

    if men_path:
        rows.extend(_prepare_recode(men_path, "male"))

    if not rows:
        raise SystemExit(
            "No usable rows. Pass at least one recode with v012/v437/v438 "
            "(women) or mv012/mv437/mv438 (men)."
        )

    os.makedirs(os.path.dirname(os.path.abspath(output_path)) or ".", exist_ok=True)

    with open(output_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["gender", "height_cm", "weight_kg", "age"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nWrote {len(rows):,} reference rows to {output_path}")
    print(
        "This is a population reference (no measurement slugs). Use it to compare "
        "the ANSUR/STEPS covariate distribution against Nigeria before training."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare DHS recodes into a population reference.")
    parser.add_argument("--women", default=None, help="DHS Individual (women's) Recode file.")
    parser.add_argument("--men", default=None, help="DHS Men's Recode file.")
    parser.add_argument("--output", required=True, help="Reference CSV output path.")
    args = parser.parse_args()

    if not args.women and not args.men:
        raise SystemExit("Pass at least one of --women / --men.")

    prepare(args.women, args.men, args.output)


if __name__ == "__main__":
    main()
