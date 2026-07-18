"""Token verification (Bagisto -> service) and callback signing (service -> Bagisto).

Launch tokens are JWTs signed by Bagisto with the shared secret (HS256). They
carry the customer context and the field definitions so the service never has
to hardcode Bagisto's measurement schema.

Callbacks are signed with an HMAC-SHA256 over `timestamp.body` using the same
shared secret, sent in the `X-Signature` / `X-Timestamp` headers, so Bagisto can
verify the payload really came from this service.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any

import jwt

from .config import get_settings


class TokenError(Exception):
    """Raised when a launch token is missing, malformed, or expired."""


def decode_launch_token(token: str) -> dict[str, Any]:
    """Validate and decode a launch JWT issued by Bagisto.

    Returns the token payload (customer context + field definitions).
    """

    if not token or not token.strip():
        raise TokenError("Missing launch token.")

    settings = get_settings()

    try:
        payload = jwt.decode(
            token,
            settings.shared_secret,
            algorithms=["HS256"],
            # `sub` may be an integer customer id; we don't use it for auth
            # semantics, so skip the (newer PyJWT) string-subject check.
            options={"require": ["exp"], "verify_sub": False},
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("Launch token has expired. Please reopen the tool.") from exc
    except jwt.InvalidTokenError as exc:
        raise TokenError("Invalid launch token.") from exc

    return payload


def sign_payload(body: bytes | str, timestamp: int | None = None) -> tuple[str, str]:
    """Sign a callback body. Returns (signature_hex, timestamp_str)."""

    settings = get_settings()

    if timestamp is None:
        timestamp = int(time.time())

    if isinstance(body, str):
        body = body.encode("utf-8")

    message = f"{timestamp}.".encode("utf-8") + body
    signature = hmac.new(
        settings.shared_secret.encode("utf-8"),
        message,
        hashlib.sha256,
    ).hexdigest()

    return signature, str(timestamp)


def build_signed_callback(payload: dict[str, Any]) -> tuple[bytes, dict[str, str]]:
    """Serialize a callback payload and produce the signed headers."""

    body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    signature, timestamp = sign_payload(body)

    headers = {
        "Content-Type": "application/json",
        "X-Signature": signature,
        "X-Timestamp": timestamp,
    }

    return body, headers
