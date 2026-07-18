"""Photo / body-scan estimator (scaffold).

Defines the provider interface a real computer-vision or third-party body-scan
integration (e.g. 3DLOOK, Bold Metrics) will implement. Until one is wired in,
`StubPhotoProvider` returns formula-based estimates flagged `source:
"photo_stub"` so the photo upload flow is fully exercisable end-to-end.
"""

from __future__ import annotations

import abc

from ..schemas import BodyInputs, FieldDef, MeasurementValue
from .formula import FormulaEstimator


class PhotoProvider(abc.ABC):
    """A provider that derives measurements from body photos."""

    name: str = "photo"

    @abc.abstractmethod
    def estimate_from_photos(
        self,
        gender: str,
        unit: str,
        inputs: BodyInputs,
        fields: list[FieldDef],
        images: list[bytes],
    ) -> dict[str, MeasurementValue]:
        raise NotImplementedError


class StubPhotoProvider(PhotoProvider):
    """Placeholder that reuses the formula estimator.

    Swap this out for a real CV/vendor provider without touching the API layer.
    """

    name = "photo_stub"

    def __init__(self) -> None:
        self._formula = FormulaEstimator()

    def estimate_from_photos(
        self,
        gender: str,
        unit: str,
        inputs: BodyInputs,
        fields: list[FieldDef],
        images: list[bytes],
    ) -> dict[str, MeasurementValue]:
        results = self._formula.estimate(gender, unit, inputs, fields)

        # Re-flag the source so the UI can show these came via the photo path.
        return {
            slug: MeasurementValue(
                value=mv.value,
                source=self.name,
                confidence=mv.confidence,
            )
            for slug, mv in results.items()
        }


def get_photo_provider() -> PhotoProvider:
    """Return the active photo provider (stub for now)."""

    return StubPhotoProvider()
