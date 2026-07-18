"""Measurement estimation endpoint."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..schemas import EstimateRequest, EstimateResponse
from ..estimators.registry import get_estimator, resolve_method

router = APIRouter(tags=["estimate"])


@router.post("/estimate", response_model=EstimateResponse)
async def estimate(payload: EstimateRequest) -> EstimateResponse:
    if not payload.fields:
        raise HTTPException(status_code=422, detail="At least one field is required.")

    method = resolve_method(payload.method)
    estimator = get_estimator(method)

    measurements = estimator.estimate(
        gender=payload.gender,
        unit=payload.unit,
        inputs=payload.inputs,
        fields=payload.fields,
    )

    return EstimateResponse(
        unit=payload.unit,
        method_used=estimator.name,
        measurements=measurements,
    )
