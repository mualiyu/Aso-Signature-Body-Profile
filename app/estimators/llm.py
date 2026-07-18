"""OpenAI-backed estimator.

Prompts the model with the customer inputs and the exact field labels Bagisto
requested, forces a strict JSON response, then clamps values to sane ranges and
converts units. Falls back to the formula estimator for any field the model
omits, so the response is always complete.
"""

from __future__ import annotations

import json
import logging

from ..config import get_settings
from ..schemas import BodyInputs, FieldDef, MeasurementValue
from .base import Estimator
from .formula import FormulaEstimator

logger = logging.getLogger(__name__)


class LLMEstimator(Estimator):
    name = "llm"

    def __init__(self) -> None:
        self._formula = FormulaEstimator()

    def estimate(
        self,
        gender: str,
        unit: str,
        inputs: BodyInputs,
        fields: list[FieldDef],
    ) -> dict[str, MeasurementValue]:
        # Formula result is both the fallback and the sanity bound.
        baseline = self._formula.estimate(gender, unit, inputs, fields)

        try:
            predicted = self._ask_openai(gender, unit, inputs, fields)
        except Exception as exc:  # noqa: BLE001 - never fail the request
            logger.warning("LLM estimate failed, using formula fallback: %s", exc)
            return baseline

        results: dict[str, MeasurementValue] = {}

        for field in fields:
            slug = field.slug
            base = baseline.get(slug)
            raw = predicted.get(slug)

            if raw is None:
                if base is not None:
                    results[slug] = base
                continue

            try:
                value = float(raw)
            except (TypeError, ValueError):
                if base is not None:
                    results[slug] = base
                continue

            # Clamp to +/-40% of the formula baseline to reject hallucinations.
            if base is not None:
                low, high = base.value * 0.6, base.value * 1.4
                value = max(low, min(high, value))

            results[slug] = MeasurementValue(
                value=round(value, 1),
                source=self.name,
                confidence=0.75,
            )

        return results

    def _ask_openai(
        self,
        gender: str,
        unit: str,
        inputs: BodyInputs,
        fields: list[FieldDef],
    ) -> dict:
        from openai import OpenAI

        settings = get_settings()

        client = OpenAI(
            api_key=settings.openai_api_key,
            organization=settings.openai_organization or None,
        )

        field_lines = "\n".join(f"- {f.slug}: {f.label} ({f.group})" for f in fields)
        unit_word = "centimeters" if unit == "cm" else "inches"
        weight_unit = "kg" if unit == "cm" else "lb"

        prompt = (
            "You are an expert Nigerian tailor's measurement assistant for "
            "native wear (kaftan, boubou, and related garments). Estimate a "
            f"{gender} customer's body measurements from the inputs below. "
            f"All lengths are in {unit_word}.\n\n"
            "Important: the slug `top_length` is kaftan length (shoulder/nape "
            "to hem of a Nigerian kaftan), not a Western shirt length. Classic "
            "men's kaftan falls around the knee; women's is typically midi.\n\n"
            f"Inputs:\n"
            f"- height: {inputs.height} {unit_word}\n"
            f"- weight: {inputs.weight} {weight_unit}\n"
            f"- age: {inputs.age}\n"
            f"- fit preference: {inputs.fit_preference or 'regular_fit'}\n"
            f"- fit notes: {', '.join(inputs.fit_notes) or 'none'}\n\n"
            f"Estimate these fields (use the slug as the JSON key):\n{field_lines}\n\n"
            "Respond with a single JSON object mapping each slug to a numeric "
            f"value in {unit_word}. No prose, no units, no extra keys."
        )

        response = client.chat.completions.create(
            model=settings.openai_model,
            temperature=0.2,
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt}],
        )

        content = response.choices[0].message.content or "{}"

        return json.loads(content)
