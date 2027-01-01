"""The gateway over MCP streamable HTTP, behind a bearer-token check.

``/mcp`` needs ``Authorization: Bearer gcgw_...`` (see ``auth.py``); anything
else gets 401 before MCP sees it. ``/healthz`` answers ``{"status": "ok"}``
with no token, for Kubernetes probes, and says nothing else.

The MCP app runs stateless (no per-client session kept in memory), so the
Deployment can run more than one pod.
"""

from __future__ import annotations

import json
import os

from mcp.server.transport_security import TransportSecuritySettings
from starlette.types import ASGIApp, Receive, Scope, Send

from mcp_gateway import audit, auth
from mcp_gateway.server import mcp

MCP_PATH = "/mcp"
HEALTH_PATH = "/healthz"


async def _json(send: Send, status: int, body: dict, extra: list | None = None) -> None:
    payload = json.dumps(body).encode()
    headers = [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(payload)).encode()),
    ]
    headers.extend(extra or [])
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": payload})


class GatewayAuth:
    """Pure-ASGI wrapper: health check, bearer check, then the caller's scope."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)  # lifespan
            return
        path = scope.get("path", "")
        if path == HEALTH_PATH and scope.get("method") in ("GET", "HEAD"):
            await _json(send, 200, {"status": "ok"})
            return
        header = ""
        for key, value in scope.get("headers", []):
            if key == b"authorization":
                header = value.decode("latin-1")
                break
        raw = header[7:].strip() if header.lower().startswith("bearer ") else ""
        caller = auth.verify(raw)
        if caller is None:
            # No token, path or address in the line: only that one was refused.
            audit.log_event("unauthorized", path=path if path == MCP_PATH else "other")
            await _json(
                send,
                401,
                {"error": "Unauthorized: a valid gateway Bearer token is required"},
                [(b"www-authenticate", b'Bearer realm="gatecrest-gateway"')],
            )
            return
        token = auth.set_caller(caller)
        try:
            await self.app(scope, receive, send)
        finally:
            auth.reset_caller(token)


def _security() -> TransportSecuritySettings:
    """Host and Origin checks against DNS rebinding.

    ``GATEWAY_ALLOWED_HOSTS`` is a comma-separated list such as
    ``mcp.gatecrest.internal,mcp.gatecrest.internal:443``. Left empty, the
    checks are off, which suits a cluster-internal Service reached by name.
    """
    hosts = [h.strip() for h in os.environ.get("GATEWAY_ALLOWED_HOSTS", "").split(",") if h.strip()]
    origins = [
        o.strip() for o in os.environ.get("GATEWAY_ALLOWED_ORIGINS", "").split(",") if o.strip()
    ]
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=bool(hosts),
        allowed_hosts=hosts,
        allowed_origins=origins,
    )


def create_app() -> ASGIApp:
    inner = mcp.streamable_http_app(
        streamable_http_path=MCP_PATH,
        stateless_http=True,
        json_response=True,
        max_request_body_size=256 * 1024,
        transport_security=_security(),
        host="0.0.0.0",  # noqa: S104 - served in a container; GatewayAuth guards every request
    )
    return GatewayAuth(inner)
