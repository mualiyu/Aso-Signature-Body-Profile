"""Placeholder training pipeline.

Fits one regressor per (gender, slug) from an exported CSV and writes a joblib
artifact consumable by `app.estimators.trained_model.TrainedModelEstimator`.

This is a documented scaffold: it runs if you give it correctly-shaped data,
but it is NOT required for the service to operate. See README.md for the
expected CSV format.

Usage:
    python -m app.training.train_baseline --input data/measurements.csv \
        --output models/measurement_model.joblib
"""

from __future__ import annotations

import argparse
import csv
import os
from collections import defaultdict

FEATURES = ["height_cm", "weight_kg", "age", "gender_male"]


def _load_rows(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _feature_vector(row: dict) -> list[float]:
    return [
        float(row["height_cm"]),
        float(row["weight_kg"]),
        float(row["age"]),
        1.0 if row.get("gender", "").strip().lower() == "male" else 0.0,
    ]


def train(input_path: str, output_path: str, min_samples: int = 25) -> None:
    try:
        import joblib
        from sklearn.linear_model import Ridge
    except ImportError as exc:  # pragma: no cover
        raise SystemExit(
            "scikit-learn and joblib are required to train. "
            "Install requirements.txt first."
        ) from exc

    rows = _load_rows(input_path)

    # Bucket (gender, slug) -> (X rows, y values)
    buckets: dict[tuple[str, str], tuple[list, list]] = defaultdict(lambda: ([], []))

    for row in rows:
        gender = row.get("gender", "").strip().lower()
        slug = row.get("slug", "").strip()

        if not gender or not slug:
            continue

        try:
            y = float(row["value_cm"])
            x = _feature_vector(row)
        except (KeyError, ValueError):
            continue

        xs, ys = buckets[(gender, slug)]
        xs.append(x)
        ys.append(y)

    models: dict[str, dict] = defaultdict(dict)
    trained, skipped = 0, 0

    for (gender, slug), (xs, ys) in buckets.items():
        if len(ys) < min_samples:
            skipped += 1
            continue

        model = Ridge(alpha=1.0)
        model.fit(xs, ys)
        models[gender][slug] = model
        trained += 1

    artifact = {
        "version": "1",
        "features": FEATURES,
        "models": dict(models),
        "unit": "cm",
    }

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    joblib.dump(artifact, output_path)

    print(f"Trained {trained} (gender, slug) models; skipped {skipped} (too few samples).")
    print(f"Artifact written to {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the measurement baseline model.")
    parser.add_argument("--input", required=True, help="Path to the exported CSV.")
    parser.add_argument("--output", required=True, help="Where to write the joblib artifact.")
    parser.add_argument("--min-samples", type=int, default=25)
    args = parser.parse_args()

    train(args.input, args.output, args.min_samples)


if __name__ == "__main__":
    main()
