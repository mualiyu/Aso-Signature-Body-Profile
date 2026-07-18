"""Train the v2 measurement model.

Reads the long-format CSV produced by `prepare_ansur.py` (or any equivalent
preparer) and fits one regressor per (gender, slug). For each bucket we:

1. Compute the FormulaEstimator's prediction on every row -> baseline residual.
2. Cross-validate three candidate strategies:
     - Ridge (absolute target)
     - HistGradientBoostingRegressor (absolute target)
     - HistGradientBoostingRegressor on the *residual* (wrapped so it still
       returns absolute cm at predict time)
3. Pick the candidate with the lowest 5-fold MAE.
4. Compare to the formula's own MAE on a held-out 20% test split.
5. Keep the model in the artifact only if it beats the formula by at least
   `--min-improvement` cm (default 0.15 cm) or `--min-relative-improvement`
   percentage points (default 3 %). Otherwise drop the slug so the formula
   continues to serve it - the trained model is only ever an improvement.

Usage:

    python -m app.training.train_v2 \
        --input  data/measurements.csv \
        --output models/measurement_model.joblib \
        --report models/training_report.md
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
from collections import defaultdict
from typing import Callable

FEATURES: list[str] = ["height_cm", "weight_kg", "age", "bmi", "gender_male"]


# ---------------------------------------------------------------------------
# Data loading + feature building
# ---------------------------------------------------------------------------


def _bmi(height_cm: float, weight_kg: float) -> float:
    height_m = height_cm / 100.0

    return weight_kg / (height_m * height_m) if height_m > 0 else 0.0


def _feature_row(row: dict) -> list[float]:
    height_cm = float(row["height_cm"])
    weight_kg = float(row["weight_kg"])

    return [
        height_cm,
        weight_kg,
        float(row["age"]),
        _bmi(height_cm, weight_kg),
        1.0 if row["gender"] == "male" else 0.0,
    ]


def _load(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))

    for r in rows:
        r["height_cm"] = float(r["height_cm"])
        r["weight_kg"] = float(r["weight_kg"])
        r["age"] = float(r["age"])
        r["value_cm"] = float(r["value_cm"])

    return rows


# ---------------------------------------------------------------------------
# Formula baseline (batch)
# ---------------------------------------------------------------------------


def _formula_predictions(gender: str, slug: str, rows: list[dict]) -> list[float]:
    """Get the FormulaEstimator's prediction for every row in the bucket."""

    from app.estimators.formula import FormulaEstimator
    from app.schemas import BodyInputs, FieldDef

    formula = FormulaEstimator()
    field = FieldDef(slug=slug, label=slug, group="upper_body")

    out: list[float] = []

    for r in rows:
        mv = formula.estimate(
            gender=gender,
            unit="cm",
            inputs=BodyInputs(
                height=r["height_cm"],
                weight=r["weight_kg"],
                age=max(int(r["age"]), 1),
            ),
            fields=[field],
        ).get(slug)

        out.append(mv.value if mv is not None else 0.0)

    return out


# ---------------------------------------------------------------------------
# Model factories + evaluation
# ---------------------------------------------------------------------------


def _make_ridge():
    from sklearn.linear_model import Ridge

    return Ridge(alpha=1.0)


def _make_hgb():
    from sklearn.ensemble import HistGradientBoostingRegressor

    return HistGradientBoostingRegressor(
        max_depth=6,
        learning_rate=0.05,
        max_iter=400,
        min_samples_leaf=20,
        random_state=17,
    )


CANDIDATES: dict[str, tuple[Callable, str]] = {
    "ridge":          (_make_ridge, "absolute"),
    "hgb":            (_make_hgb, "absolute"),
    "residual_ridge": (_make_ridge, "residual"),
    "residual_hgb":   (_make_hgb, "residual"),
}

# Slugs where the ANSUR anthropometric definition disagrees with the tailoring
# convention baked into FormulaEstimator. Training the model on ANSUR for these
# slugs produces systematically off-by-a-lot predictions:
#   - shoulder:  ANSUR biacromial (bone) is ~4-5 cm narrower than tailor's across-back.
#   - trouser_length: ANSUR waist_height - ankle_height is ~3-6 cm shorter than
#                     tailoring outseam to the shoe.
#   - waist:     ANSUR military-female waist grows faster with BMI than a civilian
#                tailor would measure through clothing.
# These slugs are dropped from training so `TrainedModelEstimator` falls back to
# the formula for them.
DEFAULT_SLUG_DENYLIST: set[str] = {"shoulder", "trouser_length", "waist"}


def _mae(y_true: list[float], y_pred: list[float]) -> float:
    return sum(abs(a - b) for a, b in zip(y_true, y_pred)) / len(y_true)


def _cv_mae(
    make_model: Callable,
    target_mode: str,
    X: list[list[float]],
    y: list[float],
    baseline: list[float],
    n_folds: int = 5,
    max_residual_cm: float | None = None,
) -> float:
    """5-fold CV MAE (in cm) for a candidate on this bucket.

    If `target_mode == "residual"` and `max_residual_cm` is set, the residual
    prediction is clipped before adding the baseline back - so we evaluate the
    exact same behaviour that the serving wrapper will exhibit.
    """

    from sklearn.model_selection import KFold
    import numpy as np

    X_np = np.array(X)
    y_np = np.array(y)
    baseline_np = np.array(baseline)

    kf = KFold(n_splits=n_folds, shuffle=True, random_state=17)

    fold_maes: list[float] = []

    for train_idx, val_idx in kf.split(X_np):
        X_tr, X_va = X_np[train_idx], X_np[val_idx]

        if target_mode == "residual":
            y_tr = y_np[train_idx] - baseline_np[train_idx]
        else:
            y_tr = y_np[train_idx]

        model = make_model()
        model.fit(X_tr, y_tr)
        pred = model.predict(X_va)

        if target_mode == "residual":
            if max_residual_cm is not None:
                pred = np.clip(pred, -max_residual_cm, max_residual_cm)

            pred = pred + baseline_np[val_idx]

        fold_maes.append(float(np.mean(np.abs(pred - y_np[val_idx]))))

    return sum(fold_maes) / len(fold_maes)


def _train_final(
    make_model: Callable,
    target_mode: str,
    X: list[list[float]],
    y: list[float],
    baseline: list[float],
    gender: str,
    slug: str,
    max_residual_cm: float | None = None,
):
    """Fit the chosen candidate on the full train set and wrap for residual mode."""

    import numpy as np

    from app.estimators.residual import ResidualToAbsoluteRegressor

    X_np = np.array(X)
    y_np = np.array(y)
    baseline_np = np.array(baseline)

    if target_mode == "residual":
        target = y_np - baseline_np
    else:
        target = y_np

    inner = make_model()
    inner.fit(X_np, target)

    if target_mode == "residual":
        return ResidualToAbsoluteRegressor(
            inner,
            gender=gender,
            slug=slug,
            feature_names=FEATURES,
            max_residual_cm=max_residual_cm,
        )

    return inner


# ---------------------------------------------------------------------------
# Main training loop
# ---------------------------------------------------------------------------


def train(
    input_path: str,
    output_path: str,
    report_path: str | None,
    min_samples: int = 100,
    min_improvement_cm: float = 0.15,
    min_relative_improvement: float = 0.03,
    residual_only: bool = False,
    deny_slugs: set[str] | None = None,
    max_residual_cm: float | None = None,
) -> None:
    try:
        import joblib  # noqa: F401
        import numpy as np  # noqa: F401
        import sklearn  # noqa: F401
    except ImportError as exc:  # pragma: no cover
        raise SystemExit(
            "scikit-learn, numpy and joblib are required. "
            "Install requirements-ml.txt first."
        ) from exc

    import joblib

    rows = _load(input_path)

    denylist = set(deny_slugs or ())
    candidate_names = (
        [n for n in CANDIDATES if n.startswith("residual_")]
        if residual_only
        else list(CANDIDATES.keys())
    )

    print(f"Loaded {len(rows):,} rows from {input_path}")
    print(f"Candidate models:            {candidate_names}")
    print(f"Slug denylist (formula only): {sorted(denylist) or '(none)'}")
    print(f"Residual cap:                {max_residual_cm} cm")

    # Bucket rows by (gender, slug).
    buckets: dict[tuple[str, str], list[dict]] = defaultdict(list)

    for r in rows:
        buckets[(r["gender"], r["slug"])].append(r)

    trained: dict[str, dict] = defaultdict(dict)
    metrics: dict[str, dict] = defaultdict(dict)
    kept, skipped_small, kept_formula, skipped_deny = 0, 0, 0, 0

    report_rows: list[dict] = []

    for (gender, slug), bucket in sorted(buckets.items()):
        n = len(bucket)

        if slug in denylist:
            skipped_deny += 1
            print(f"  [{gender}/{slug:15s}] n={n:5d}  -- denylisted (definitional mismatch; formula serves this)")
            continue

        if n < min_samples:
            skipped_small += 1
            print(f"  [{gender}/{slug:15s}] n={n:5d}  -- skipped (below --min-samples)")
            continue

        # Split into a held-out 20% test set (deterministic).
        from sklearn.model_selection import train_test_split
        import numpy as np

        train_rows, test_rows = train_test_split(bucket, test_size=0.2, random_state=17)

        X_train = [_feature_row(r) for r in train_rows]
        y_train = [r["value_cm"] for r in train_rows]

        X_test = [_feature_row(r) for r in test_rows]
        y_test = [r["value_cm"] for r in test_rows]

        baseline_train = _formula_predictions(gender, slug, train_rows)
        baseline_test = _formula_predictions(gender, slug, test_rows)

        formula_test_mae = _mae(y_test, baseline_test)

        # Cross-validate each candidate on the train set.
        cv_maes: dict[str, float] = {}

        for name in candidate_names:
            factory, mode = CANDIDATES[name]
            cv_maes[name] = _cv_mae(
                factory,
                mode,
                X_train,
                y_train,
                baseline_train,
                max_residual_cm=max_residual_cm,
            )

        best_name = min(cv_maes, key=cv_maes.get)
        best_factory, best_mode = CANDIDATES[best_name]

        # Fit final on full train + score on the held-out test set.
        final_model = _train_final(
            best_factory,
            best_mode,
            X_train,
            y_train,
            baseline_train,
            gender,
            slug,
            max_residual_cm=max_residual_cm,
        )

        # For scoring purposes, wrap or not - the residual wrapper handles it
        # internally. `final_model.predict(X_test)` always returns absolute cm.
        preds = list(final_model.predict(np.array(X_test)))
        model_test_mae = _mae(y_test, preds)

        improvement_cm = formula_test_mae - model_test_mae
        relative = improvement_cm / max(formula_test_mae, 1e-6)
        beats_formula = (
            improvement_cm >= min_improvement_cm
            and relative >= min_relative_improvement
        )

        def _r(name: str) -> float | None:
            return round(cv_maes[name], 3) if name in cv_maes else None

        row_report = {
            "gender": gender,
            "slug": slug,
            "n_train": len(train_rows),
            "n_test": len(test_rows),
            "formula_mae": round(formula_test_mae, 3),
            "ridge_mae": _r("ridge"),
            "hgb_mae": _r("hgb"),
            "residual_ridge_mae": _r("residual_ridge"),
            "residual_hgb_mae": _r("residual_hgb"),
            "chosen": best_name,
            "chosen_test_mae": round(model_test_mae, 3),
            "improvement_cm": round(improvement_cm, 3),
            "kept_in_artifact": beats_formula,
        }
        report_rows.append(row_report)

        marker = "OK" if beats_formula else "--"
        print(
            f"  [{gender}/{slug:15s}] n={n:5d}  formula_mae={formula_test_mae:5.2f}  "
            f"best={best_name:12s} test_mae={model_test_mae:5.2f}  "
            f"delta={improvement_cm:+.2f}cm  {marker}"
        )

        if beats_formula:
            trained[gender][slug] = final_model
            metrics[gender][slug] = {
                "mae_cm": round(model_test_mae, 3),
                "baseline_mae_cm": round(formula_test_mae, 3),
                "improvement_cm": round(improvement_cm, 3),
                "kind": best_name,
                "n_train": len(train_rows),
                "n_test": len(test_rows),
            }
            kept += 1
        else:
            kept_formula += 1

    artifact = {
        "version": "2",
        "features": FEATURES,
        "target": "absolute",  # per-model mode is stored on the wrapper itself
        "unit": "cm",
        "models": {g: dict(sl) for g, sl in trained.items()},
        "metrics": {g: dict(sl) for g, sl in metrics.items()},
        "trained_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "notes": f"trained on {input_path}",
        "config": {
            "residual_only": residual_only,
            "max_residual_cm": max_residual_cm,
            "deny_slugs": sorted(denylist),
            "candidate_names": candidate_names,
        },
    }

    os.makedirs(os.path.dirname(os.path.abspath(output_path)) or ".", exist_ok=True)
    joblib.dump(artifact, output_path)

    print("\nSummary:")
    print(f"  Slugs trained + kept:            {kept}")
    print(f"  Slugs skipped (below threshold): {skipped_small}")
    print(f"  Slugs dropped (formula wins):    {kept_formula}")
    print(f"  Slugs on denylist (formula):     {skipped_deny}")
    print(f"  Artifact written to:             {output_path}")

    if report_path:
        _write_report(report_path, report_rows, artifact)
        print(f"  Report written to:               {report_path}")


def _write_report(path: str, rows: list[dict], artifact: dict) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)

    lines: list[str] = []
    lines.append("# Measurement Model Training Report")
    lines.append("")
    lines.append(f"- Trained at: `{artifact['trained_at']}`")
    lines.append(f"- Features:   `{', '.join(artifact['features'])}`")
    lines.append(f"- Notes:      {artifact['notes']}")
    lines.append("")
    lines.append(
        "| gender | slug | n_train | n_test | formula_mae | ridge_mae | hgb_mae | "
        "residual_ridge_mae | residual_hgb_mae | chosen | chosen_test_mae | improvement_cm | kept |"
    )
    lines.append(
        "|--------|------|--------:|-------:|------------:|----------:|--------:|"
        "------------------:|----------------:|--------|----------------:|---------------:|:----:|"
    )

    def _fmt(x: float | None) -> str:
        return "-" if x is None else f"{x:.2f}"

    for r in rows:
        lines.append(
            f"| {r['gender']} | `{r['slug']}` | {r['n_train']} | {r['n_test']} | "
            f"{r['formula_mae']:.2f} | {_fmt(r['ridge_mae'])} | {_fmt(r['hgb_mae'])} | "
            f"{_fmt(r['residual_ridge_mae'])} | {_fmt(r['residual_hgb_mae'])} | "
            f"`{r['chosen']}` | {r['chosen_test_mae']:.2f} | "
            f"{r['improvement_cm']:+.2f} | {'yes' if r['kept_in_artifact'] else 'no'} |"
        )

    lines.append("")
    lines.append("## Artifact metrics")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps(artifact["metrics"], indent=2))
    lines.append("```")

    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the Aso measurement model.")
    parser.add_argument("--input", required=True, help="Long-format training CSV.")
    parser.add_argument("--output", required=True, help="Joblib artifact path.")
    parser.add_argument("--report", default=None, help="Optional markdown report path.")
    parser.add_argument("--min-samples", type=int, default=100)
    parser.add_argument("--min-improvement", type=float, default=0.15)
    parser.add_argument("--min-relative-improvement", type=float, default=0.03)
    parser.add_argument(
        "--residual-only",
        action="store_true",
        help="Restrict candidates to residual-on-formula variants only (safer, "
        "guarantees model can only refine the formula anchor).",
    )
    parser.add_argument(
        "--max-residual-cm",
        type=float,
        default=None,
        help="Cap absolute residual (cm) so an out-of-distribution model prediction "
        "can never pull the answer far away from the formula. Recommend 3.0 with "
        "--residual-only.",
    )
    parser.add_argument(
        "--deny-slug",
        action="append",
        default=None,
        help="Slug to drop from training (the formula continues to serve it). "
        "Pass multiple times. Defaults to the ANSUR/tailoring definitional mismatches: "
        f"{sorted(DEFAULT_SLUG_DENYLIST)}.",
    )
    args = parser.parse_args()

    deny = set(args.deny_slug) if args.deny_slug is not None else set(DEFAULT_SLUG_DENYLIST)

    train(
        args.input,
        args.output,
        args.report,
        min_samples=args.min_samples,
        min_improvement_cm=args.min_improvement,
        min_relative_improvement=args.min_relative_improvement,
        residual_only=args.residual_only,
        deny_slugs=deny,
        max_residual_cm=args.max_residual_cm,
    )


if __name__ == "__main__":
    main()
