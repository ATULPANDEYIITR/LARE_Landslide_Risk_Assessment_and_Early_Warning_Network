"""Bounded, local-first HTTP interface for LARE."""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlsplit

from . import MODEL_VERSION
from .models import InputValidationError
from .risk import DEFAULT_CONFIG, LandslideRiskEngine, RiskModelConfig

_DEFAULT_MAX_REQUEST_BYTES = 65_536


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"invalid JSON numeric constant: {value}")


class LAREHTTPServer(ThreadingHTTPServer):
    """Threaded server carrying one immutable assessment engine."""

    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: tuple[str, int], engine: LandslideRiskEngine, max_request_bytes: int) -> None:
        self.engine = engine
        self.max_request_bytes = max_request_bytes
        super().__init__(address, LARERequestHandler)


class LARERequestHandler(BaseHTTPRequestHandler):
    """HTTP handlers return JSON and never expose tracebacks to clients."""

    server_version = "LARE"
    sys_version = ""

    def log_message(self, format: str, *args: Any) -> None:
        # Avoid logging station payloads or client-supplied values by default.
        return

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, separators=(",", ":"), allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if urlsplit(self.path).path != "/healthz":
            self._send_json(404, {"error": "not_found", "message": "endpoint not found"})
            return
        self._send_json(200, {"status": "ok", "service": "LARE", "model_version": MODEL_VERSION})

    def do_POST(self) -> None:
        if urlsplit(self.path).path != "/v1/assess":
            self._send_json(404, {"error": "not_found", "message": "endpoint not found"})
            return
        content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            self._send_json(415, {"error": "unsupported_media_type", "message": "Content-Type must be application/json"})
            return
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            self._send_json(411, {"error": "length_required", "message": "Content-Length is required"})
            return
        try:
            length = int(raw_length)
        except ValueError:
            self._send_json(400, {"error": "invalid_content_length", "message": "Content-Length must be an integer"})
            return
        if length <= 0:
            self._send_json(400, {"error": "empty_body", "message": "request body must not be empty"})
            return
        if length > self.server.max_request_bytes:
            self._send_json(413, {"error": "payload_too_large", "message": "request body exceeds configured limit"})
            return
        try:
            raw_body = self.rfile.read(length)
            if len(raw_body) != length:
                raise ValueError("request body is incomplete")
            payload = json.loads(raw_body.decode("utf-8"), parse_constant=_reject_json_constant)
            result = self.server.engine.assess(payload).to_dict()
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError, InputValidationError) as exc:
            self._send_json(400, {"error": "invalid_observation", "message": str(exc)})
            return
        self._send_json(200, result)


def configured_max_request_bytes() -> int:
    raw = os.getenv("LARE_MAX_REQUEST_BYTES", str(_DEFAULT_MAX_REQUEST_BYTES))
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError("LARE_MAX_REQUEST_BYTES must be an integer") from exc
    if not 1024 <= value <= 1_048_576:
        raise ValueError("LARE_MAX_REQUEST_BYTES must be between 1024 and 1048576")
    return value


def serve(host: str = "127.0.0.1", port: int = 8080, config: RiskModelConfig = DEFAULT_CONFIG) -> None:
    if not 1 <= port <= 65535:
        raise ValueError("port must be between 1 and 65535")
    max_bytes = configured_max_request_bytes()
    server = LAREHTTPServer((host, port), LandslideRiskEngine(config), max_bytes)
    print(f"LARE listening on http://{host}:{port} (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
