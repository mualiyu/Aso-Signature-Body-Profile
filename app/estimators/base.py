"""Estimator interface + shared unit/anthropometric helpers."""

from __future__ import annotations

import abc

from ..schemas import BodyInputs, FieldDef, MeasurementValue


class Estimator(abc.ABC):
    """Abstract base for all measurement estimators.

    An estimator receives the customer inputs plus the exact list of fields
    Bagisto asked for and returns a value per requested slug. Estimators only
    ever produce values for the requested slugs, so the store stays the single
    source of truth for its measurement schema.
    """

    #: short identifier stored as `source` on each measurement value
    name: str = "base"

    @abc.abstractmethod
    def estimate(
        self,
        gender: str,
        unit: str,
        inputs: BodyInputs,
        fields: list[FieldDef],
    ) -> dict[str, MeasurementValue]:
        """Return {slug: MeasurementValue} for every requested field."""
        raise NotImplementedError


# --- Unit helpers -----------------------------------------------------------

CM_PER_INCH = 2.54
KG_PER_LB = 0.45359237


def to_metric(unit: str, height: float, weight: float) -> tuple[float, float]:
    """Normalize inputs to (height_cm, weight_kg) regardless of request unit."""

    if unit == "inches":
        return height * CM_PER_INCH, weight * KG_PER_LB

    return height, weight


def from_cm(value_cm: float, unit: str) -> float:
    """Convert a cm value into the request unit and round sensibly."""

    if unit == "inches":
        return round(value_cm / CM_PER_INCH, 1)

    return round(value_cm, 1)


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))
