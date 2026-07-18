"""Launch-token validation -> customer context for the wizard."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..config import get_settings
from ..schemas import (
    CustomerContext,
    FieldDef,
    FitOptions,
    SessionRequest,
    SessionResponse,
)
from ..security import TokenError, decode_launch_token

router = APIRouter(tags=["session"])


@router.post("/session", response_model=SessionResponse)
async def create_session(payload: SessionRequest) -> SessionResponse:
    """Validate the signed token Bagisto handed the wizard and return context.

    The token carries everything the wizard needs (gender, unit, field
    definitions, fit options, optional existing profile), so Bagisto's
    `MeasurementFields` stays the single source of truth.
    """

    try:
        claims = decode_launch_token(payload.token)
    except TokenError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    settings = get_settings()

    customer = CustomerContext(
        gender=claims.get("gender", "female"),
        unit=claims.get("unit", "inches"),
        name=claims.get("name"),
    )

    fields = [FieldDef(**f) for f in claims.get("fields", [])]

    fit_options = FitOptions(
        fit_preferences=claims.get("fit_preferences", {}),
        fit_note_options=claims.get("fit_note_options", {}),
    )

    return SessionResponse(
        customer=customer,
        fields=fields,
        fit_options=fit_options,
        existing_profile=claims.get("existing_profile"),
        return_url=claims.get("return_url"),
        default_method=settings.default_method,
        calculating_min_ms=settings.calculating_min_ms,
        privacy_policy_url=settings.privacy_policy_url or None,
    )
