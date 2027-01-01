"""Calls one app endpoint from the catalog and returns its JSON.

The client only sends the method and path that ``catalog.Endpoint`` names,
never follows a redirect (a redirect could carry the app token somewhere
else), and stops reading a response past ``MAX_RESPONSE_BYTES``. Errors come
back as ``GatewayError`` with a short code and a message that holds no token,
URL or stack trace.
"""

from __future__ import annotations

import json
from typing import Any

import httpx

from mcp_gateway.catalog import Endpoint
from mcp_gateway.config import AppConfig

MAX_RESPONSE_BYTES = 8 * 1024 * 1024
USER_AGENT = "gatecrest-mcp-gateway"


class GatewayError(Exception):
    def __init__(self, code: str, message: str, status: int | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def _app_error_text(resp: httpx.Response, body: bytes) -> str:
    """The app's own short error message, when it sent one as JSON."""
    try:
        data = json.loads(body)
    except ValueError:
        return ""
    if isinstance(data, dict) and isinstance(data.get("error"), str):
        return data["error"][:300]
    return ""


def call(
    app: AppConfig,
    ep: Endpoint,
    body: dict | None = None,
    transport: httpx.BaseTransport | None = None,
) -> Any:
    if ep.method not in ("GET", "POST") or not ep.path.startswith("/external/api/"):
        # Catalog entries are fixed in code; this guards against a bad edit.
        raise GatewayError("not_allowed", "That endpoint is not on the gateway's allow-list")
    headers = {
        "Authorization": f"Bearer {app.token}",
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
    }
    try:
        with httpx.Client(
            verify=app.verify_tls,
            timeout=app.timeout,
            follow_redirects=False,
            transport=transport,
        ) as client:
            with client.stream(
                ep.method,
                app.base_url + ep.path,
                headers=headers,
                json=body if ep.method == "POST" else None,
            ) as resp:
                chunks: list[bytes] = []
                size = 0
                for chunk in resp.iter_bytes():
                    size += len(chunk)
                    if size > MAX_RESPONSE_BYTES:
                        raise GatewayError("too_large", "The app's answer was too large to pass on")
                    chunks.append(chunk)
                raw = b"".join(chunks)
    except httpx.TimeoutException:
        raise GatewayError("timeout", "The app did not answer in time") from None
    except httpx.TransportError as exc:
        raise GatewayError(
            "unreachable", f"Could not reach the app ({type(exc).__name__})"
        ) from None

    status = resp.status_code
    if 300 <= status < 400:
        raise GatewayError("redirected", "The app answered with a redirect", status)
    if status == 401 or status == 403:
        raise GatewayError("app_auth_failed", "The app refused the gateway's token for it", status)
    if status == 503:
        text = _app_error_text(resp, raw) or "The app's external API is switched off"
        raise GatewayError("app_unavailable", text, status)
    if status == 400:
        text = _app_error_text(resp, raw) or "The app rejected the request"
        raise GatewayError("bad_request", text, status)
    if status >= 400:
        raise GatewayError("app_error", f"The app answered with HTTP {status}", status)
    try:
        return json.loads(raw)
    except ValueError:
        raise GatewayError("bad_response", "The app's answer was not JSON", status) from None
