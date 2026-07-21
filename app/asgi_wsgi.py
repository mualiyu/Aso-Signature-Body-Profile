"""A minimal, synchronous ASGI -> WSGI adapter.

Why this exists: cPanel/LiteSpeed runs Python apps through ``lswsgi`` (a plain
WSGI runner). Bridging with a2wsgi hangs under lswsgi because a2wsgi drives the
ASGI app from a persistent background thread + event loop, which does not
cooperate with lswsgi's process model.

This adapter instead runs the ASGI app to completion with a fresh event loop per
request (``asyncio.run``) and returns the fully-buffered response as an ordinary
blocking WSGI call — the only thing lswsgi expects. It handles the request/
response shapes this service uses (JSON + static files); it does not stream.
"""

from __future__ import annotations

import asyncio
from http import HTTPStatus
from urllib.parse import unquote


def _build_scope(environ: dict) -> dict:
    headers = []
    for key, value in environ.items():
        if key.startswith("HTTP_"):
            name = key[5:].replace("_", "-").lower().encode("latin1")
            headers.append((name, str(value).encode("latin1")))
    if environ.get("CONTENT_TYPE"):
        headers.append((b"content-type", str(environ["CONTENT_TYPE"]).encode("latin1")))
    if environ.get("CONTENT_LENGTH"):
        headers.append((b"content-length", str(environ["CONTENT_LENGTH"]).encode("latin1")))

    path = environ.get("PATH_INFO", "")
    try:
        port = int(environ.get("SERVER_PORT") or 0)
    except (TypeError, ValueError):
        port = 0

    return {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": environ.get("SERVER_PROTOCOL", "HTTP/1.1").split("/")[-1],
        "method": environ.get("REQUEST_METHOD", "GET"),
        "scheme": environ.get("wsgi.url_scheme", "http"),
        "path": unquote(path),
        "raw_path": path.encode("latin1"),
        "query_string": environ.get("QUERY_STRING", "").encode("latin1"),
        "root_path": environ.get("SCRIPT_NAME", ""),
        "headers": headers,
        "server": (environ.get("SERVER_NAME", ""), port),
        "client": (environ.get("REMOTE_ADDR", ""), 0),
    }


def to_wsgi(asgi_app):
    """Wrap an ASGI application as a synchronous WSGI callable."""

    def application(environ, start_response):
        # Read the request body, bounded by CONTENT_LENGTH (never an unbounded
        # read, which could block under lswsgi).
        try:
            length = int(environ.get("CONTENT_LENGTH") or 0)
        except (TypeError, ValueError):
            length = 0
        body = environ["wsgi.input"].read(length) if length > 0 else b""

        scope = _build_scope(environ)
        response = {"status": 500, "headers": [], "body": bytearray()}
        _sent = False

        async def receive():
            nonlocal _sent
            if not _sent:
                _sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            return {"type": "http.disconnect"}

        async def send(message):
            if message["type"] == "http.response.start":
                response["status"] = message["status"]
                response["headers"] = message.get("headers", [])
            elif message["type"] == "http.response.body":
                response["body"].extend(message.get("body", b""))

        asyncio.run(asgi_app(scope, receive, send))

        try:
            phrase = HTTPStatus(response["status"]).phrase
        except ValueError:
            phrase = ""
        start_response(
            f"{response['status']} {phrase}".strip(),
            [(k.decode("latin1"), v.decode("latin1")) for k, v in response["headers"]],
        )
        return [bytes(response["body"])]

    return application
