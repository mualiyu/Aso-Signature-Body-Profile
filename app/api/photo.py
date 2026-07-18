"""Photo / body-scan estimation endpoint (stub-backed for now)."""

from __future__ import annotations

import json

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from ..estimators.photo import get_photo_provider
from ..schemas import BodyInputs, EstimateResponse, EstimateRequest

router = APIRouter(tags=["estimate"])


@router.post("/estimate/photo", response_model=EstimateResponse)
async def estimate_photo(
    data: str = Form(..., description="JSON: {gender, unit, inputs, fields}"),
    files: list[UploadFile] = File(default_factory=list),
) -> EstimateResponse:
    """Estimate from uploaded body photos.

    `data` is the same JSON shape as /v1/estimate (method is ignored). Photos
    are read and passed to the active provider. The stub provider returns
    formula-based values flagged `source: photo_stub` until a real CV model or
    vendor is integrated.
    """

    try:
        parsed = json.loads(data)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail="Invalid JSON in `data`.") from exc

    try:
        request = EstimateRequest(**{**parsed, "method": "formula"})
    except Exception as exc:  # noqa: BLE001 - surface validation cleanly
        raise HTTPException(status_code=422, detail=f"Invalid payload: {exc}") from exc

    images: list[bytes] = []
    for upload in files:
        images.append(await upload.read())

    provider = get_photo_provider()

    measurements = provider.estimate_from_photos(
        gender=request.gender,
        unit=request.unit,
        inputs=request.inputs,
        fields=request.fields,
        images=images,
    )

    return EstimateResponse(
        unit=request.unit,
        method_used=provider.name,
        measurements=measurements,
        notes=(
            "Photo-based estimates are experimental. Please review each value. "
            f"{len(images)} photo(s) received."
        ),
    )
