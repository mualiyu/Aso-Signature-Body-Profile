"""FastAPI application entrypoint.

Mounts the JSON API under /v1 and serves the built Vue wizard SPA (if present)
from app/static so the whole product ships as a single deployable unit.
"""

from __future__ import annotations

import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .api import complete, estimate, health, photo, session

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    debug=settings.debug,
)

# Wildcard origins and credentialed requests are mutually exclusive in the
# browser CORS model, so only send credentials when origins are pinned. Pin
# CORS_ORIGINS to the storefront origin in production (see .env.example).
_cors_origins = settings.cors_origin_list
_allow_credentials = _cors_origins != ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=_allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """Attach baseline security headers, incl. iframe-embedding controls.

    The wizard is designed to be embedded by the storefront. `frame-ancestors`
    (CSP) is the modern control for that; set STOREFRONT_ORIGIN to allow it.
    When unset we fall back to same-origin-only framing.
    """

    response = await call_next(request)

    origin = settings.storefront_origin.strip()
    frame_ancestors = f"'self' {origin}" if origin else "'self'"
    response.headers["Content-Security-Policy"] = f"frame-ancestors {frame_ancestors}"

    # X-Frame-Options can't express an allow-list (ALLOW-FROM is obsolete), so
    # only set it when we are NOT intentionally allowing a cross-origin embed.
    if not origin:
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")

    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")

    return response


# --- API routes -------------------------------------------------------------
app.include_router(health.router, prefix="/v1")
app.include_router(session.router, prefix="/v1")
app.include_router(estimate.router, prefix="/v1")
app.include_router(photo.router, prefix="/v1")
app.include_router(complete.router, prefix="/v1")


# --- SPA hosting ------------------------------------------------------------
STATIC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "static"))
_ASSETS_DIR = os.path.join(STATIC_DIR, "assets")
_INDEX_FILE = os.path.join(STATIC_DIR, "index.html")

if os.path.isdir(_ASSETS_DIR):
    app.mount("/assets", StaticFiles(directory=_ASSETS_DIR), name="assets")


@app.get("/", include_in_schema=False)
async def spa_root():
    if os.path.exists(_INDEX_FILE):
        return FileResponse(_INDEX_FILE)

    return JSONResponse(
        {
            "service": settings.app_name,
            "status": "ok",
            "note": "Wizard SPA not built yet. Run `npm run build` in ./frontend.",
        }
    )


@app.get("/{full_path:path}", include_in_schema=False)
async def spa_fallback(full_path: str):
    """Serve a real static file if one exists (e.g. /hockerty/*.jpg, favicon),
    else the SPA index for client-side routing. Never shadow the /v1 API or the
    mounted /assets."""

    if full_path.startswith("v1") or full_path.startswith("assets"):
        return JSONResponse({"detail": "Not Found"}, status_code=404)

    # Public files Vite copied to the SPA root live under STATIC_DIR. Serve them
    # directly, guarding against path traversal (e.g. "../config.py").
    if full_path:
        candidate = os.path.normpath(os.path.join(STATIC_DIR, full_path))
        if candidate.startswith(STATIC_DIR + os.sep) and os.path.isfile(candidate):
            return FileResponse(candidate)

    if os.path.exists(_INDEX_FILE):
        return FileResponse(_INDEX_FILE)

    return JSONResponse({"detail": "Not Found"}, status_code=404)
