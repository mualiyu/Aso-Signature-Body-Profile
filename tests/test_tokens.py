"""Launch-token validation + /v1/session tests."""

import time

import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.security import TokenError, decode_launch_token, sign_payload

client = TestClient(app)


def _make_token(**overrides) -> str:
    settings = get_settings()
    payload = {
        "sub": 42,
        "gender": "male",
        "unit": "cm",
        "name": "Test Customer",
        "fields": [
            {"slug": "chest", "label": "Chest", "group": "upper_body"},
        ],
        "return_url": "http://store.test/customer/measurements",
        "exp": int(time.time()) + 600,
    }
    payload.update(overrides)

    return jwt.encode(payload, settings.shared_secret, algorithm="HS256")


def test_valid_token_decodes():
    claims = decode_launch_token(_make_token())
    assert claims["sub"] == 42
    assert claims["gender"] == "male"


def test_expired_token_rejected():
    with pytest.raises(TokenError):
        decode_launch_token(_make_token(exp=int(time.time()) - 10))


def test_missing_token_rejected():
    with pytest.raises(TokenError):
        decode_launch_token("")


def test_tampered_token_rejected():
    token = _make_token()
    with pytest.raises(TokenError):
        decode_launch_token(token + "tamper")


def test_session_endpoint_returns_context():
    response = client.post("/v1/session", json={"token": _make_token()})
    assert response.status_code == 200
    body = response.json()
    assert body["customer"]["gender"] == "male"
    assert body["fields"][0]["slug"] == "chest"
    assert body["return_url"] == "http://store.test/customer/measurements"


def test_session_endpoint_rejects_bad_token():
    response = client.post("/v1/session", json={"token": "not-a-jwt"})
    assert response.status_code == 401


def test_callback_signature_is_deterministic():
    sig1, ts = sign_payload(b"hello", timestamp=1000)
    sig2, _ = sign_payload(b"hello", timestamp=1000)
    assert sig1 == sig2
    assert ts == "1000"
