"""The synchronous ASGI->WSGI adapter used for cPanel/LiteSpeed (lswsgi)."""

import io
import json

from app.asgi_wsgi import to_wsgi
from app.main import app

application = to_wsgi(app)


def _call(method: str, path: str, body: bytes = b""):
    env = {
        "REQUEST_METHOD": method,
        "PATH_INFO": path,
        "QUERY_STRING": "",
        "SERVER_NAME": "x",
        "SERVER_PORT": "443",
        "SERVER_PROTOCOL": "HTTP/1.1",
        "wsgi.version": (1, 0),
        "wsgi.url_scheme": "https",
        "wsgi.input": io.BytesIO(body),
        "wsgi.errors": io.BytesIO(),
        "wsgi.multithread": True,
        "wsgi.multiprocess": True,
        "wsgi.run_once": False,
    }
    if body:
        env["CONTENT_LENGTH"] = str(len(body))
        env["CONTENT_TYPE"] = "application/json"

    captured = {}

    def start_response(status, headers, exc_info=None):
        captured["status"] = status
        captured["headers"] = headers

    out = b"".join(application(env, start_response))
    return captured["status"], dict(captured["headers"]), out


def test_adapter_get_health():
    status, headers, body = _call("GET", "/v1/health")
    assert status.startswith("200")
    assert "frame-ancestors" in headers.get("content-security-policy", "")
    assert json.loads(body)["status"] == "ok"


def test_adapter_post_with_body():
    payload = json.dumps(
        {
            "gender": "male",
            "unit": "cm",
            "method": "formula",
            "inputs": {"height": 178, "weight": 76, "age": 30},
            "fields": [{"slug": "chest", "label": "Chest", "group": "upper_body"}],
        }
    ).encode()

    status, _headers, body = _call("POST", "/v1/estimate", payload)
    assert status.startswith("200")
    assert json.loads(body)["measurements"]["chest"]["value"] > 0
