"""Trained scikit-learn estimator (scaffold).

Loads a joblib artifact produced by `app/training/train_baseline.py` once you
have enough historical measurement data exported from Bagisto. The artifact is
expected to be a dict:

    {
        "version": "1",
        "features": ["height_cm", "weight_kg", "age", "gender_male"],
        "models": { "<gender>": { "<slug>": <fitted regressor> } },
        "unit": "cm",
    }

Until such an artifact exists this class raises on init and the registry falls
back to the LLM/formula chain, so nothing breaks.
"""

from __future__ import annotations

import logging

from ..config import get_settings
from ..schemas import BodyInputs, FieldDef, MeasurementValue
from .base import Estimator, from_cm, to_metric
from .formula import FormulaEstimator

logger = logging.getLogger(__name__)


class TrainedModelEstimator(Estimator):
    name = "model"

    def __init__(self) -> None:
        settings = get_settings()

        if not settings.has_trained_model:
            raise RuntimeError("MODEL_PATH is not set or the artifact is missing.")

        import joblib  # imported lazily so the base image stays slim if unused

        self._artifact = joblib.load(settings.model_path)
        self._models = self._artifact.get("models", {})
        self._features = self._artifact.get("features", [])
        self._formula = FormulaEstimator()

    def estimate(
        self,
        gender: str,
        unit: str,
        inputs: BodyInputs,
        fields: list[FieldDef],
    ) -> dict[str, MeasurementValue]:
        baseline = self._formula.estimate(gender, unit, inputs, fields)

        gender_models = self._models.get(gender)

        if not gender_models:
            return baseline

        height_cm, weight_kg = to_metric(unit, inputs.height, inputs.weight)
        feature_row = self._build_features(gender, height_cm, weight_kg, inputs.age)

        results: dict[str, MeasurementValue] = {}

        for field in fields:
            slug = field.slug
            model = gender_models.get(slug)

            if model is None:
                if slug in baseline:
                    results[slug] = baseline[slug]
                continue

            try:
                pred_cm = float(model.predict([feature_row])[0])
            except Exception as exc:  # noqa: BLE001
                logger.warning("Model predict failed for %s: %s", slug, exc)
                if slug in baseline:
                    results[slug] = baseline[slug]
                continue

            results[slug] = MeasurementValue(
                value=from_cm(pred_cm, unit),
                source=self.name,
                confidence=0.85,
            )

        return results

    def _build_features(self, gender: str, height_cm: float, weight_kg: float, age: int) -> list[float]:
        """Assemble the feature vector in the artifact's declared order."""

        height_m = height_cm / 100.0
        bmi = weight_kg / (height_m * height_m) if height_m > 0 else 0.0

        values = {
            "height_cm": height_cm,
            "weight_kg": weight_kg,
            "age": float(age),
            "bmi": bmi,
            "gender_male": 1.0 if gender == "male" else 0.0,
            "gender_female": 1.0 if gender == "female" else 0.0,
        }

        return [values.get(name, 0.0) for name in self._features]
