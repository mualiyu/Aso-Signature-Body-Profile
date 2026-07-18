"""Residual-on-formula regressor wrapper.

The idea: instead of predicting a raw measurement (e.g. chest circumference in cm),
we train the underlying regressor to predict the *residual* between the ground truth
and what the deterministic FormulaEstimator would have said. At serve time we add
the formula's prediction back on, so the wrapper still exposes a plain `.predict(X)`
that returns absolute cm values.

Why this is nice:

- The formula already encodes solid anthropometric priors. The model only has to
  learn the *error pattern*, which is a much smaller signal.
- Slugs where the formula is already close (e.g. lengths from height) get a small,
  well-behaved residual to fit.
- The wrapper is invisible to `TrainedModelEstimator` - it still just calls
  `model.predict([feature_row])[0]`.

The class lives with the estimator code (not the training code) so that joblib can
load the artifact without importing the training package at all.
"""

from __future__ import annotations

from typing import Sequence


class ResidualToAbsoluteRegressor:
    """Wraps a fitted sklearn-style regressor that predicts residuals.

    Serialised inside the joblib artifact. On `.predict(X)` it:

        residual = self.inner.predict(X)
        baseline = FormulaEstimator().estimate(...) -> cm
        return baseline + residual

    One instance is fitted per (gender, slug). Gender and slug are baked in at
    construction time so `.predict(X)` needs no extra arguments.
    """

    # Bump if the internal layout ever changes so old artifacts fail loudly.
    version: int = 2

    def __init__(
        self,
        inner,
        gender: str,
        slug: str,
        feature_names: Sequence[str],
        max_residual_cm: float | None = None,
    ) -> None:
        self.inner = inner
        self.gender = gender
        self.slug = slug
        self.feature_names = list(feature_names)
        # Hard cap on how far the trained residual can pull us away from the
        # formula. Guards against out-of-distribution inputs producing unhinged
        # predictions - the formula is a stable tailoring anchor even when the
        # model extrapolates wildly.
        self.max_residual_cm = max_residual_cm

        # Cache the positions of the demographic features so we can rebuild a
        # BodyInputs from any single feature row at predict time.
        try:
            self._h_idx = self.feature_names.index("height_cm")
        except ValueError as exc:
            raise ValueError("feature_names must include 'height_cm'") from exc

        try:
            self._w_idx = self.feature_names.index("weight_kg")
        except ValueError as exc:
            raise ValueError("feature_names must include 'weight_kg'") from exc

        try:
            self._a_idx = self.feature_names.index("age")
        except ValueError as exc:
            raise ValueError("feature_names must include 'age'") from exc

    def predict(self, X):
        # Delayed imports so joblib can unpickle the class without dragging the
        # entire FastAPI stack in.
        from .formula import FormulaEstimator
        from ..schemas import BodyInputs, FieldDef

        formula = FormulaEstimator()
        field = FieldDef(slug=self.slug, label=self.slug, group="upper_body")

        # `max_residual_cm` may be missing on artifacts serialised before v2.
        cap = getattr(self, "max_residual_cm", None)

        rows = list(X)
        residuals = list(self.inner.predict(rows))

        results = []

        for row, residual in zip(rows, residuals):
            row_list = list(row)
            height = float(row_list[self._h_idx])
            weight = float(row_list[self._w_idx])
            age = int(round(float(row_list[self._a_idx])))

            baseline_map = formula.estimate(
                gender=self.gender,
                unit="cm",
                inputs=BodyInputs(height=height, weight=weight, age=max(age, 1)),
                fields=[field],
            )

            baseline = baseline_map.get(self.slug)
            baseline_cm = baseline.value if baseline is not None else 0.0

            r = float(residual)

            if cap is not None:
                r = max(-cap, min(cap, r))

            results.append(baseline_cm + r)

        return results
