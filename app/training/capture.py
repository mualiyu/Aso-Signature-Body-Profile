"""Best-effort training-data capture.

Appends one JSON line per completed profile to a local JSONL file so the model
can later be retrained on real Aso customers (not just ANSUR bootstrap data).

Design goals:

- Never breaks the wizard: any exception is caught and logged, request keeps flowing.
- Zero PII: only the anthropometric numbers land on disk. Customer id, email, name,
  photo refs are all dropped.
- Unit-normalised: everything is written in `cm` / `kg` regardless of the wizard's
  unit toggle, so training code can consume the file directly.
- Opt-out via config: setting `SUBMISSIONS_LOG_PATH=` (empty) disables the hook.

Line format:

    {"at": "2026-07-06T23:45:00Z",
     "gender": "male",
     "unit_source": "inches",
     "height_cm": 180.3,
     "weight_kg": 79.4,
     "age": 32,
     "fit_preference": "regular_fit",
     "fit_notes": [],
     "body_shape": null,
     "notice": {"shown": true, "version": "2026-07-18", "at": "2026-07-06T23:45:00Z"},
     "measurements": {
         "chest": {"value_cm": 101.6, "group": "upper_body"},
         "waist": {"value_cm": 86.4, "group": "upper_body"}
     }}
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from ..config import get_settings
from ..estimators.base import CM_PER_INCH, to_metric
from ..schemas import CompleteRequest

logger = logging.getLogger(__name__)


def _to_cm(value: float, unit: str) -> float:
    return value * CM_PER_INCH if unit == "inches" else value


def _normalise_measurements(payload: CompleteRequest) -> dict[str, dict]:
    out: dict[str, dict] = {}

    for slug, entry in (payload.measurements or {}).items():
        if not isinstance(entry, dict):
            continue

        raw = entry.get("value")

        if raw is None or raw == "":
            continue

        try:
            value_cm = _to_cm(float(raw), payload.unit)
        except (TypeError, ValueError):
            continue

        out[slug] = {"value_cm": round(value_cm, 2), "group": entry.get("group")}

    for custom in payload.custom or []:
        try:
            value_cm = _to_cm(float(custom.value), payload.unit)
        except (TypeError, ValueError):
            continue

        # Prefix custom rows so they never collide with canonical slugs.
        out[f"custom:{custom.name}"] = {"value_cm": round(value_cm, 2), "group": "custom"}

    return out


def record_submission(payload: CompleteRequest, notified_at: str | None = None) -> None:
    """Append a single anonymised JSON line for future retraining. Never raises.

    `notified_at` is the server-stamped time the customer proceeded after being
    shown the data-use notice; it is recorded alongside the numbers for
    training-data provenance.
    """

    settings = get_settings()
    log_path = (settings.submissions_log_path or "").strip()

    if not log_path:
        return

    try:
        inputs = payload.inputs
        height_cm: float | None = None
        weight_kg: float | None = None
        age: int | None = None
        body_shape = None

        if inputs is not None:
            height_cm, weight_kg = to_metric(payload.unit, inputs.height, inputs.weight)
            age = inputs.age
            body_shape = inputs.body_shape

        record = {
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "gender": payload.gender,
            "unit_source": payload.unit,
            "height_cm": None if height_cm is None else round(height_cm, 1),
            "weight_kg": None if weight_kg is None else round(weight_kg, 1),
            "age": age,
            "fit_preference": payload.fit_preference,
            "fit_notes": list(payload.fit_notes or []),
            "body_shape": body_shape,
            "notice": {
                "shown": bool(payload.data_use_notice_ack),
                "version": payload.notice_version,
                "at": notified_at,
            },
            "measurements": _normalise_measurements(payload),
        }

        path = Path(log_path)

        if not path.is_absolute():
            path = Path.cwd() / path

        path.parent.mkdir(parents=True, exist_ok=True)

        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")

        logger.debug("Captured submission to %s", path)
    except Exception:  # noqa: BLE001
        logger.warning("Submission capture failed; ignoring.", exc_info=True)
