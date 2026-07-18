"""Liveness + capability reporting."""

from __future__ import annotations

from fastapi import APIRouter

from ..config import get_settings
from ..estimators.registry import available_methods

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict:
    settings = get_settings()

    return {
        "status": "ok",
        "service": settings.app_name,
        "env": settings.app_env,
        "default_method": settings.default_method,
        "estimators": available_methods(),
    }
