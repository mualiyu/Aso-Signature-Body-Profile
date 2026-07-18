"""Estimator selection with an auto fallback chain.

`auto` resolves to the strongest available brain without any API change:

    trained model (if MODEL_PATH exists) -> LLM (if OpenAI key set) -> formula

An explicit `method` is honored when possible, but always degrades gracefully
to the formula estimator so a response is guaranteed.
"""

from __future__ import annotations

import logging

from ..config import get_settings
from .base import Estimator
from .formula import FormulaEstimator

logger = logging.getLogger(__name__)

_formula = FormulaEstimator()


def available_methods() -> dict[str, bool]:
    """Which estimators can currently run (surfaced by /v1/health)."""

    settings = get_settings()

    return {
        "formula": True,
        "llm": settings.has_openai,
        "model": settings.has_trained_model,
        "photo": True,  # stub is always available
    }


def resolve_method(requested: str) -> str:
    """Turn the requested method into a concrete, runnable one."""

    settings = get_settings()
    caps = available_methods()

    if requested == "auto":
        if caps["model"]:
            return "model"
        if caps["llm"]:
            return "llm"
        return "formula"

    # Explicit request: honor it if runnable, else fall back to formula.
    if requested in caps and caps[requested]:
        return requested

    if requested in {"llm", "model"}:
        logger.info("Method '%s' unavailable; falling back to formula.", requested)

    return "formula"


def get_estimator(method: str) -> Estimator:
    """Instantiate the concrete estimator for a resolved method."""

    if method == "llm":
        from .llm import LLMEstimator

        return LLMEstimator()

    if method == "model":
        from .trained_model import TrainedModelEstimator

        try:
            return TrainedModelEstimator()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Trained model load failed, using formula: %s", exc)
            return _formula

    return _formula
