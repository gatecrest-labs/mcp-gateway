import json

import pytest
from starlette.testclient import TestClient

from mcp_gateway import auth
from mcp_gateway.http_app import create_app

ACCEPT = "application/json, text/event-stream"


def _rpc(c, token, method, params, rid=1, version=None):
    headers = {"Authorization": f"Bearer {token}", "Accept": ACCEPT}
    if version:
        headers["mcp-protocol-version"] = version
    return c.post(
        "/mcp",
        headers=headers,
        json={"jsonrpc": "2.0", "id": rid, "method": method, "params": params},
    )


@pytest.fixture
def http(monkeypatch):
    monkeypatch.setenv("GATEWAY_DEMO", "true")
    with TestClient(create_app()) as c:
        yield c


def _init(c, token):
    r = _rpc(
        c,
        token,
        "initialize",
        {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "t", "version": "1"},
        },
    )
    assert r.status_code == 200
    return r.json()["result"]["protocolVersion"]


def _tool(c, token, version, name, args):
    r = _rpc(c, token, "tools/call", {"name": name, "arguments": args}, rid=2, version=version)
    assert r.status_code == 200
    return json.loads(r.json()["result"]["content"][0]["text"])


def test_health_needs_no_token(http):
    r = http.get("/healthz")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


@pytest.mark.parametrize("header", [None, "Bearer nope", "Basic abc", "Bearer gcgw_wrong"])
def test_mcp_refuses_missing_or_bad_tokens(http, header, capsys):
    headers = {"Accept": ACCEPT}
    if header:
        headers["Authorization"] = header
    r = http.post("/mcp", headers=headers, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r.status_code == 401
    assert r.headers["www-authenticate"].startswith("Bearer")
    assert "nope" not in capsys.readouterr().err


def test_tool_call_over_http_respects_token_scope(http):
    raw, _ = auth.create_token("f5-only", ["f5health"])
    version = _init(http, raw)
    assert (
        _tool(http, raw, version, "executive_summary", {"app": "f5health"})["summary"]["demo"]
        is True
    )
    denied = _tool(http, raw, version, "executive_summary", {"app": "chkhealth"})
    assert denied["error_code"] == "app_not_allowed"

    r = _rpc(http, raw, "tools/list", {}, rid=3, version=version)
    names = {t["name"] for t in r.json()["result"]["tools"]}
    assert "zone_query" in names and "list_apps" in names


def test_revoked_token_stops_working(http):
    raw, record = auth.create_token("tmp", ["*"])
    _init(http, raw)
    auth.revoke_token(record["id"])
    assert _rpc(http, raw, "tools/list", {}).status_code == 401
