"""Deterministic anthropometric baseline estimator.

Produces plausible starting values from height, weight, age and gender using
simple, transparent ratios. It needs no API key and no training data, so it is
the always-available safety net and the fallback for every other estimator.

The numbers are intentionally conservative estimates meant to be *reviewed and
edited* by the customer - exactly the Hockerty model.
"""

from __future__ import annotations

from ..schemas import BodyInputs, FieldDef, MeasurementValue
from .base import Estimator, clamp, from_cm, to_metric

# Fit preference nudges applied to circumference measurements (fraction).
_FIT_ADJUST = {
    "slim_fit": -0.01,
    "regular_fit": 0.0,
    "relaxed_fit": 0.015,
    "flowing_loose_fit": 0.03,
}

# Fit-note nudges for specific regions (fraction added to matching slugs).
_FIT_NOTE_REGION = {
    "broad_shoulders": {"shoulder": 0.05},
    "long_arms": {"sleeve_length": 0.06},
    "short_arms": {"sleeve_length": -0.06},
    "large_hips": {"hip": 0.05, "thighs_laps": 0.04},
    "big_tummy": {"stomach": 0.06, "waist": 0.05},
    "very_slim_frame": {"chest": -0.03, "waist": -0.04, "bust": -0.03},
    "tall_frame": {"top_length": 0.05, "trouser_length": 0.05, "dress_length": 0.05},
    "short_frame": {"top_length": -0.05, "trouser_length": -0.05, "dress_length": -0.05},
}


class FormulaEstimator(Estimator):
    name = "formula"

    def estimate(
        self,
        gender: str,
        unit: str,
        inputs: BodyInputs,
        fields: list[FieldDef],
    ) -> dict[str, MeasurementValue]:
        height_cm, weight_kg = to_metric(unit, inputs.height, inputs.weight)

        height_m = height_cm / 100.0
        bmi = weight_kg / (height_m * height_m) if height_m > 0 else 22.0

        # Girth factor: how much circumferences scale relative to a lean baseline.
        girth = clamp((bmi / 22.0) ** 0.5, 0.82, 1.35)

        fit_adjust = _FIT_ADJUST.get(inputs.fit_preference or "regular_fit", 0.0)

        base_cm = self._base_values(gender, height_cm, girth)

        # Apply per-note regional nudges.
        for note in inputs.fit_notes or []:
            for slug, delta in _FIT_NOTE_REGION.get(note, {}).items():
                if slug in base_cm:
                    base_cm[slug] *= 1 + delta

        results: dict[str, MeasurementValue] = {}

        for field in fields:
            slug = field.slug
            value_cm = base_cm.get(slug)

            if value_cm is None:
                # Unknown/custom slug: skip - the customer can fill it manually.
                continue

            if slug in _CIRCUMFERENCE_SLUGS:
                value_cm *= 1 + fit_adjust

            results[slug] = MeasurementValue(
                value=from_cm(value_cm, unit),
                source=self.name,
                confidence=_CONFIDENCE.get(slug, 0.6),
            )

        return results

    def _base_values(self, gender: str, h: float, girth: float) -> dict[str, float]:
        """Base measurements in centimeters before fit adjustments."""

        if gender == "male":
            return {
                # Circumferences (scale with girth)
                "neck": 37.5 * girth * (h / 176),
                "chest": 98.0 * girth * (h / 176),
                "bust": 98.0 * girth * (h / 176),  # alias for chest on the male block
                "stomach": 88.0 * girth * (h / 176),
                "waist": 84.0 * girth * (h / 176),
                "hip": 100.0 * girth * (h / 176),
                "round_sleeve": 33.0 * girth,
                "thighs_laps": 56.0 * girth,
                "round_knee": 38.0 * girth,
                # Widths / lengths (scale with height)
                "shoulder": 46.5 * (h / 176),
                "sleeve_length": 0.34 * h,
                # Nigerian kaftan (native wear), not a Western shirt —
                # classic men's length falls around the knee (~0.55 × height).
                "top_length": 0.55 * h,
                "trouser_length": 0.60 * h,
                "skirt_length": 0.36 * h,
                "dress_length": 0.62 * h,
                "shorts_length": 0.22 * h,
            }

        # female (default)
        return {
            "neck": 32.0 * girth * (h / 164),
            "chest": 86.0 * girth * (h / 164),
            "bust": 90.0 * girth * (h / 164),
            "stomach": 80.0 * girth * (h / 164),
            "waist": 72.0 * girth * (h / 164),
            "hip": 98.0 * girth * (h / 164),
            "round_sleeve": 29.0 * girth,
            "thighs_laps": 55.0 * girth,
            "round_knee": 36.0 * girth,
            "shoulder": 39.5 * (h / 164),
            "sleeve_length": 0.32 * h,
            # Nigerian kaftan / boubou top length (midi native wear),
            # longer than a blouse; shorter than full dress_length.
            "top_length": 0.52 * h,
            "trouser_length": 0.60 * h,
            "skirt_length": 0.36 * h,
            "dress_length": 0.62 * h,
            "shorts_length": 0.22 * h,
        }


_CIRCUMFERENCE_SLUGS = {
    "neck",
    "chest",
    "stomach",
    "waist",
    "bust",
    "hip",
    "round_sleeve",
    "thighs_laps",
    "round_knee",
}

# Length/width measurements are more predictable from height than girths.
_CONFIDENCE = {
    "shoulder": 0.7,
    "sleeve_length": 0.72,
    "top_length": 0.7,
    "trouser_length": 0.72,
    "skirt_length": 0.68,
    "dress_length": 0.68,
    "shorts_length": 0.66,
    "neck": 0.62,
    "chest": 0.65,
    "bust": 0.63,
    "waist": 0.58,
    "stomach": 0.55,
    "hip": 0.63,
    "round_sleeve": 0.6,
    "thighs_laps": 0.58,
    "round_knee": 0.58,
}
