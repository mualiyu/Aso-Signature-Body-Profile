"""Compare a training pool's body distribution against a population reference.

Answers one question before you spend hours training: *is the data I'm about to
train on shaped like the customers I'll serve?* If the ANSUR/STEPS training pool
is, say, 6 cm taller and 10 kg heavier than the Nigerian DHS reference, a model
fit on it will systematically over-predict for real Aso customers and you should
lean on the residual-only trainer (which keeps the anthropometric prior) or
reweight.

It prints mean / sd / percentiles of height, weight, age and BMI per gender for
both files and the gap between them. No plotting, no dependencies beyond stdlib.

Usage
-----
    python -m app.training.compare_distribution \
        --train     data/measurements_all.csv \
        --reference data/dhs_reference.csv
"""

from __future__ import annotations

import argparse
import csv
import statistics
from collections import defaultdict


def _bmi(h_cm: float, w_kg: float) -> float:
    m = h_cm / 100.0

    return w_kg / (m * m) if m > 0 else 0.0


def _load_people(path: str) -> dict[str, list[dict]]:
    """Collapse a long-format or reference CSV to one record per person.

    Long-format files repeat a person across slug rows, so we dedupe on the
    (gender, height, weight, age) tuple to avoid weighting tall people by how
    many measurements they happen to have.
    """

    seen: set[tuple] = set()
    by_gender: dict[str, list[dict]] = defaultdict(list)

    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            try:
                g = row["gender"]
                h = round(float(row["height_cm"]), 1)
                w = round(float(row["weight_kg"]), 1)
                a = int(round(float(row["age"])))
            except (KeyError, ValueError, TypeError):
                continue

            key = (g, h, w, a)
            if key in seen:
                continue

            seen.add(key)
            by_gender[g].append({"height_cm": h, "weight_kg": w, "age": a, "bmi": _bmi(h, w)})

    return by_gender


def _pct(xs: list[float], p: float) -> float:
    if not xs:
        return 0.0

    ordered = sorted(xs)
    idx = min(len(ordered) - 1, max(0, int(round(p / 100.0 * (len(ordered) - 1)))))

    return ordered[idx]


def _describe(records: list[dict], field: str) -> dict[str, float]:
    xs = [r[field] for r in records]

    return {
        "n": len(xs),
        "mean": statistics.mean(xs) if xs else 0.0,
        "sd": statistics.pstdev(xs) if len(xs) > 1 else 0.0,
        "p05": _pct(xs, 5),
        "p50": _pct(xs, 50),
        "p95": _pct(xs, 95),
    }


def compare(train_path: str, reference_path: str) -> None:
    train = _load_people(train_path)
    ref = _load_people(reference_path)

    genders = sorted(set(train) | set(ref))
    fields = ["height_cm", "weight_kg", "age", "bmi"]

    print(f"train pool:  {train_path}")
    print(f"reference:   {reference_path}")

    for gender in genders:
        t_rows = train.get(gender, [])
        r_rows = ref.get(gender, [])

        print(f"\n=== {gender} ===  train n={len(t_rows):,}   reference n={len(r_rows):,}")

        if not t_rows or not r_rows:
            print("  (one side has no rows for this gender - skipping gap)")
            continue

        print(f"  {'field':10s} {'train_mean':>11s} {'ref_mean':>10s} {'gap':>8s} "
              f"{'train_sd':>9s} {'ref_sd':>7s}")

        for field in fields:
            t = _describe(t_rows, field)
            r = _describe(r_rows, field)
            gap = t["mean"] - r["mean"]

            print(f"  {field:10s} {t['mean']:11.1f} {r['mean']:10.1f} {gap:+8.1f} "
                  f"{t['sd']:9.1f} {r['sd']:7.1f}")

        # A blunt shift flag: mean height/weight off by more than ~1 reference sd.
        t_h, r_h = _describe(t_rows, "height_cm"), _describe(r_rows, "height_cm")
        t_w, r_w = _describe(t_rows, "weight_kg"), _describe(r_rows, "weight_kg")

        flags = []
        if r_h["sd"] and abs(t_h["mean"] - r_h["mean"]) > r_h["sd"]:
            flags.append(f"height off by {t_h['mean'] - r_h['mean']:+.1f}cm (> ref sd)")
        if r_w["sd"] and abs(t_w["mean"] - r_w["mean"]) > r_w["sd"]:
            flags.append(f"weight off by {t_w['mean'] - r_w['mean']:+.1f}kg (> ref sd)")

        if flags:
            print("  ⚠ covariate shift: " + "; ".join(flags))
            print("    -> prefer `train_v2 --residual-only --max-residual-cm 3.0` "
                  "so the model can only refine the formula, not override it.")
        else:
            print("  ✓ distributions are close; standard training is fine.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare training vs reference body distribution.")
    parser.add_argument("--train", required=True, help="Long-format training CSV.")
    parser.add_argument("--reference", required=True, help="DHS reference CSV (gender,height_cm,weight_kg,age).")
    args = parser.parse_args()

    compare(args.train, args.reference)


if __name__ == "__main__":
    main()
