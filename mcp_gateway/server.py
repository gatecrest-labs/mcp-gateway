"""The gateway's MCP tools: one place for Claude to read every Gatecrest app.

Every tool is read-only and routes to one endpoint in ``catalog.py``. The
``app`` argument picks which app answers, limited to the apps that offer
that kind of answer. Failures come back as ``{"error", "error_code"}`` so
Claude can explain them; a stack trace never leaves the process.
"""

from __future__ import annotations

import functools
import inspect
import sys
import time
from typing import Any, Callable, Literal

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from mcp_gateway import __version__, audit, catalog, client, config, demo
from mcp_gateway.auth import current_caller

MAX_PAGE = 500
MAX_TEXT = 2000
MAX_DEVICES = 50

INSTRUCTIONS = (
    "Read-only access to the Gatecrest apps (4tLog, 4tHealth, 4tHealth+, chkHealth, "
    "f5Health). Call list_apps first to see which apps this gateway can reach. No tool "
    "changes anything in an app or on a device."
)

mcp = MCPServer(name="gatecrest-gateway", version=__version__, instructions=INSTRUCTIONS)
_READ = ToolAnnotations(read_only_hint=True, open_world_hint=False, idempotent_hint=True)


def _app_literal(capability: str) -> Any:
    return Literal[tuple(catalog.apps_with(capability))]  # type: ignore[valid-type]


SummaryApp = _app_literal(catalog.EXECUTIVE_SUMMARY)
ZoneApp = _app_literal(catalog.ZONE_LIST)


class ToolError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _error(code: str, message: str) -> dict:
    return {"error": message, "error_code": code}


def _fetch(tool: str, app_id: str, capability: str, body: dict | None = None) -> Any:
    """Check the caller may use the app, then ask it (or the demo data)."""
    started = time.monotonic()
    caller = current_caller()
    outcome, status = "ok", None
    try:
        ep = catalog.endpoint(app_id, capability)
        if ep is None:
            raise ToolError("not_supported", f"{app_id} has no {capability} answer")
        if not caller.may_use(app_id):
            raise ToolError("app_not_allowed", f"This gateway token may not reach {app_id}")
        if config.demo_mode():
            return demo.answer(app_id, capability, body)
        try:
            apps = config.load_apps()
        except config.ConfigError as exc:
            raise ToolError("bad_config", str(exc)) from None
        app = apps.get(app_id)
        if app is None:
            raise ToolError(
                "not_configured",
                f"{app_id} is not set up on this gateway (no base_url or no "
                f"{config.token_env_name(app_id)})",
            )
        try:
            return client.call(app, ep, body)
        except client.GatewayError as exc:
            status = exc.status
            raise ToolError(exc.code, exc.message) from None
    except ToolError as exc:
        outcome = exc.code
        raise
    except Exception:
        outcome = "internal_error"
        raise
    finally:
        audit.log_call(
            tool=tool,
            app=app_id,
            outcome=outcome,
            status=status,
            started=started,
            caller_id=caller.token_id,
        )


def _tool(fn: Callable[..., dict]) -> Callable[..., dict]:
    """Turn failures into an error dict Claude can read, never a stack trace."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs) -> dict:
        try:
            return fn(*args, **kwargs)
        except ToolError as exc:
            return _error(exc.code, exc.message)
        except Exception as exc:  # noqa: BLE001 - reported, never raised to the client
            print(f"mcp_gateway: {fn.__name__} failed ({type(exc).__name__})", file=sys.stderr)
            return _error("internal_error", f"Unexpected error ({type(exc).__name__})")

    wrapper.__doc__ = inspect.cleandoc(fn.__doc__ or "")
    return wrapper


def _page(rows: list, offset: int, limit: int) -> dict:
    offset = max(0, offset)
    limit = min(max(1, limit), MAX_PAGE)
    window = rows[offset : offset + limit]
    nxt = offset + len(window)
    return {
        "total": len(rows),
        "offset": offset,
        "returned": len(window),
        "next_offset": nxt if nxt < len(rows) else None,
        "items": window,
    }


def _text(name: str, value: str, required: bool = True) -> str:
    value = (value or "").strip()
    if required and not value:
        raise ToolError("bad_request", f"{name} is required")
    if len(value) > MAX_TEXT:
        raise ToolError("bad_request", f"{name} is longer than {MAX_TEXT} characters")
    return value


# ── Tools ─────────────────────────────────────────────────────────────────────


@mcp.tool(annotations=_READ)
@_tool
def list_apps() -> dict:
    """List the Gatecrest apps this gateway can reach and what each can answer.

    Shows every app the gateway knows, whether it is set up here, whether your
    token may use it, and which tools work with it. Call this first.
    """
    caller = current_caller()
    demo_on = config.demo_mode()
    try:
        configured = set(catalog.APPS) if demo_on else set(config.load_apps())
        config_error = None
    except config.ConfigError as exc:
        configured, config_error = set(), str(exc)
    tool_for = {
        catalog.EXECUTIVE_SUMMARY: "executive_summary",
        catalog.ZONE_QUERY: "zone_query",
        catalog.ZONE_LIST: "list_zones",
        catalog.ZONE_POLICIES: "list_zone_policies",
        catalog.LOG_USAGE: "log_usage",
    }
    apps = [
        {
            "app": kind.app_id,
            "name": kind.display_name,
            "about": kind.description,
            "configured": kind.app_id in configured,
            "allowed": caller.may_use(kind.app_id),
            "tools": [tool_for[ep.capability] for ep in kind.endpoints],
        }
        for kind in catalog.APPS.values()
    ]
    result: dict = {"demo": demo_on, "apps": apps}
    if config_error:
        result["config_error"] = config_error
    return result


@mcp.tool(annotations=_READ)
@_tool
def executive_summary(app: SummaryApp) -> dict:
    """An app's fleet health summary, the same one 4tExecutive shows.

    4tLog: FortiAnalyzer health, threats, admin access and VPN.
    4tHealth+: firewall counts, hygiene score, version compliance, backups, PSIRT.
    chkHealth: Check Point management and gateway health.
    f5Health: BIG-IP devices, pools, certificates and advisories.
    """
    data = _fetch("executive_summary", app, catalog.EXECUTIVE_SUMMARY)
    return {"app": app, "summary": data}


@mcp.tool(annotations=_READ)
@_tool
def list_zones(app: ZoneApp, offset: int = 0, limit: int = 100) -> dict:
    """The network zones in an app's segmentation policy, with their subnets.

    Pages through the zones: pass next_offset back as offset for more.
    """
    data = _fetch("list_zones", app, catalog.ZONE_LIST)
    zones = data.get("zones", []) if isinstance(data, dict) else []
    page = _page(zones, offset, limit)
    page["total_subnets"] = data.get("total_subnets") if isinstance(data, dict) else None
    return {"app": app, **page}


@mcp.tool(annotations=_READ)
@_tool
def list_zone_policies(app: ZoneApp, offset: int = 0, limit: int = 100) -> dict:
    """The zone-to-zone segmentation policies in an app, in policy order.

    Pages through the policies: pass next_offset back as offset for more.
    """
    data = _fetch("list_zone_policies", app, catalog.ZONE_POLICIES)
    rows = data if isinstance(data, list) else []
    return {"app": app, **_page(rows, offset, limit)}


@mcp.tool(annotations=_READ)
@_tool
def zone_query(app: ZoneApp, src: str, dst: str, service: str = "") -> dict:
    """Check flows against an app's zone segmentation policy.

    src and dst take one or more IPs or subnets, separated by commas or spaces.
    service is optional (for example "tcp/443"). Returns each flow's zones and
    its verdict (allowed, blocked or exception needed). Changes nothing.
    """
    body = {
        "src": _text("src", src),
        "dst": _text("dst", dst),
        "service": _text("service", service, required=False),
        "verbose": True,
    }
    data = _fetch("zone_query", app, catalog.ZONE_QUERY, body)
    return {"app": app, "result": data}


@mcp.tool(annotations=_READ)
@_tool
def log_usage(adom: str, devices: list[str], policyid: int, days: int = 7) -> dict:
    """Traffic that matched one firewall policy, from 4tLog's FortiAnalyzer logs.

    adom: the FortiAnalyzer ADOM. devices: firewall names (up to 50).
    policyid: the policy ID. days: how far back to look, 1 to 60.
    Runs a log search on FortiAnalyzer, so it can take up to about 75 seconds.
    """
    adom = _text("adom", adom)
    names = [d.strip() for d in devices or [] if isinstance(d, str) and d.strip()]
    if not names:
        raise ToolError("bad_request", "devices must list at least one firewall name")
    if len(names) > MAX_DEVICES:
        raise ToolError("bad_request", f"devices is limited to {MAX_DEVICES} names")
    if isinstance(policyid, bool) or not isinstance(policyid, int) or policyid <= 0:
        raise ToolError("bad_request", "policyid must be a positive whole number")
    if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= 60:
        raise ToolError("bad_request", "days must be a whole number from 1 to 60")
    body = {"adom": adom, "devices": names, "policyid": policyid, "days": days}
    data = _fetch("log_usage", "4tlog", catalog.LOG_USAGE, body)
    return {"app": "4tlog", "result": data}
