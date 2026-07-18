"""Profile completion: map the wizard payload and push it back to Bagisto."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, HTTPException

from ..config import get_settings
from ..schemas import CompleteRequest, CompleteResponse
from ..security import TokenError, build_signed_callback, decode_launch_token
from ..training.capture import record_submission

logger = logging.getLogger(__name__)

router = APIRouter(tags=["profiles"])


@router.post("/profiles/complete", response_model=CompleteResponse)
async def complete(payload: CompleteRequest) -> CompleteResponse:
    """Persist a finished profile by calling Bagisto's signed callback.

    The original launch token is forwarded so Bagisto can re-derive the trusted
    customer id server-side rather than trusting any client-supplied id.
    """

    try:
        claims = decode_launch_token(payload.token)
    except TokenError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    # The customer is shown a data-use notice in the wizard (no acceptance step
    # required). We record when they proceeded for provenance.
    notified_at = _utc_now_iso()

    # Record the anthropometric numbers for future model retraining, tagged with
    # the notice that was shown (best-effort; never fails the request).
    record_submission(payload, notified_at=notified_at)

    settings = get_settings()
    return_url = claims.get("return_url")

    callback_payload = {
        "token": payload.token,
        "profile_id": claims.get("profile_id"),
        "create_profile": claims.get("profile_id") is None,
        "profile_name": payload.profile_name,
        "gender": payload.gender,
        "unit": payload.unit,
        "fit_preference": payload.fit_preference,
        "fit_notes": payload.fit_notes,
        "fit_notes_other": payload.fit_notes_other,
        "measurements": _nest_measurements(payload.measurements),
        "custom": [c.model_dump() for c in payload.custom],
        "photo_refs": payload.photo_refs,
        # Data-use notice, forwarded so the store keeps a record of what was shown.
        "data_use_notice_ack": payload.data_use_notice_ack,
        "notice_version": payload.notice_version,
        "notified_at": notified_at,
        "source": "measurement_service",
    }

    if not settings.bagisto_callback_url:
        # No callback configured (e.g. local UI testing). Report success without
        # persisting so the wizard can still complete its flow.
        logger.info("BAGISTO_CALLBACK_URL not set; skipping persistence.")
        return CompleteResponse(
            saved=False,
            return_url=return_url,
            message="Profile completed (callback not configured).",
        )

    body, headers = build_signed_callback(callback_payload)

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                settings.bagisto_callback_url,
                content=body,
                headers=headers,
            )
    except httpx.HTTPError as exc:
        logger.error("Callback request failed: %s", exc)
        raise HTTPException(status_code=502, detail="Could not reach the store.") from exc

    if response.status_code >= 400:
        logger.error("Callback rejected (%s): %s", response.status_code, response.text)
        raise HTTPException(status_code=502, detail="The store rejected the profile.")

    return CompleteResponse(
        saved=True,
        return_url=return_url,
        message="Profile saved to your account.",
    )


def _utc_now_iso() -> str:
    """Server-authoritative UTC timestamp, e.g. '2026-07-18T09:30:00Z'."""

    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def _nest_measurements(flat: dict[str, dict]) -> dict[str, dict]:
    """Turn {slug: {value, group}} into {group: {slug: {value}}}.

    This matches the shape `MeasurementService::save()` reads on the Bagisto
    side (`measurements.{group}.{slug}.value`).
    """

    nested: dict[str, dict] = {}

    for slug, entry in flat.items():
        if not isinstance(entry, dict):
            continue

        group = entry.get("group") or "custom"
        value = entry.get("value")

        if value is None or value == "":
            continue

        nested.setdefault(group, {})[slug] = {"value": value}

    return nested
