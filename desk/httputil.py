"""Shared HTTP helpers for the serverless functions: JSON I/O, size limits, security headers, logging."""

import json
import logging
from http.server import BaseHTTPRequestHandler

from .config import MAX_BODY_BYTES

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("api")

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Cache-Control": "no-store",
}


class RequestTooLargeError(Exception):
    """The request body exceeds MAX_BODY_BYTES."""


def read_json(handler: BaseHTTPRequestHandler) -> dict:
    """Read and parse the JSON body, enforcing the size limit."""
    n = int(handler.headers.get("content-length", 0) or 0)
    if n > MAX_BODY_BYTES:
        raise RequestTooLargeError(f"request body over {MAX_BODY_BYTES} bytes")
    raw = handler.rfile.read(n) if n else b"{}"
    try:
        return json.loads(raw or b"{}")
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON: {exc.msg}") from exc


def send_json(handler: BaseHTTPRequestHandler, code: int, payload: object) -> None:
    """Write a JSON response with the standard security headers."""
    body = json.dumps(payload, ensure_ascii=False).encode()
    handler.send_response(code)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    for k, v in SECURITY_HEADERS.items():
        handler.send_header(k, v)
    handler.end_headers()
    handler.wfile.write(body)
