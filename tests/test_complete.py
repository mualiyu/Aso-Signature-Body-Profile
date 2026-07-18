"""/v1/profiles/complete — data-use notice recording (non-blocking) + capture."""

import json
import time

import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.schemas import CompleteRequest
from app.training.capture import record_submission

client = TestClient(app)


@pytest.fixture(autouse=True)
def _isolate_submissions(tmp_path, monkeypatch):
    """Never let endpoint tests append to the real training-data file."""
    monkeypatch.setattr(get_settings(), "submissions_log_path", str(tmp_path / "submissions.jsonl"))


def _token(**overrides) -> str:
    settings = get_settings()
    payload = {
        "sub": 7,
        "gender": "male",
        "unit": "cm",
        "return_url": "http://store.test/account",
        "exp": int(time.time()) + 600,
    }
    payload.update(overrides)
    return jwt.encode(payload, settings.shared_secret, algorithm="HS256")


def _complete_body(**overrides) -> dict:
    body = {
        "token": _token(),
        "profile_name": "Test profile",
        "gender": "male",
        "unit": "cm",
        "measurements": {"chest": {"value": 100.0, "group": "upper_body"}},
        "inputs": {"height": 178, "weight": 76, "age": 30},
        "data_use_notice_ack": True,
        "notice_version": "2026-07-18",
    }
    body.update(overrides)
    return body


def test_complete_succeeds():
    # BAGISTO_CALLBACK_URL is unset in tests, so this completes without persisting.
    response = client.post("/v1/profiles/complete", json=_complete_body())
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    assert body["saved"] is False  # no callback url configured


def test_complete_is_not_blocked_without_notice_ack():
    # The notice is informational, not a gate — completion still succeeds.
    response = client.post("/v1/profiles/complete", json=_complete_body(data_use_notice_ack=False))
    assert response.status_code == 200


def test_complete_requires_valid_token():
    response = client.post("/v1/profiles/complete", json=_complete_body(token="not-a-jwt"))
    assert response.status_code == 401


def test_capture_records_notice_block(tmp_path, monkeypatch):
    log_file = tmp_path / "submissions.jsonl"
    monkeypatch.setattr(get_settings(), "submissions_log_path", str(log_file))

    payload = CompleteRequest(**_complete_body())
    record_submission(payload, notified_at="2026-07-18T09:30:00Z")

    record = json.loads(log_file.read_text().strip())
    assert record["notice"] == {
        "shown": True,
        "version": "2026-07-18",
        "at": "2026-07-18T09:30:00Z",
    }
    assert record["measurements"]["chest"]["value_cm"] == 100.0
