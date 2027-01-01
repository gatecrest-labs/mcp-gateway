import json

import pytest

from mcp_gateway import catalog, client, server


@pytest.fixture
def recorded(monkeypatch, write_apps):
    """Configure every app and record what the gateway would send each one."""
    write_apps({a: {"base_url": f"https://{a}.example"} for a in catalog.APPS})
    for a in catalog.APPS:
        monkeypatch.setenv("GATEWAY_TOKEN_" + a.upper().replace("-", "_"), f"secret-{a}")
    calls = []

    def fake_call(app, ep, body=None, transport=None):
        calls.append((app.app_id, ep.method, ep.path, body))
        if ep.capability == catalog.ZONE_LIST:
            return {"zones": [{"name": f"z{i}"} for i in range(250)], "total_subnets": 9}
        if ep.capability == catalog.ZONE_POLICIES:
            return [{"index": i} for i in range(3)]
        return {"from": app.app_id}

    monkeypatch.setattr(client, "call", fake_call)
    return calls


def test_executive_summary_routes_to_the_chosen_app(recorded):
    assert server.executive_summary("chkhealth") == {
        "app": "chkhealth",
        "summary": {"from": "chkhealth"},
    }
    assert recorded == [("chkhealth", "GET", "/external/api/executive/summary", None)]


def test_app_without_the_capability_is_refused(recorded):
    result = server.executive_summary("4thealth")
    assert result["error_code"] == "not_supported"
    assert recorded == []


def test_zone_query_body(recorded):
    server.zone_query("4thealth-plus", " 10.1.1.1, 10.1.1.2 ", "10.9.9.9", "tcp/443")
    assert recorded == [
        (
            "4thealth-plus",
            "POST",
            "/external/api/zone/query",
            {"src": "10.1.1.1, 10.1.1.2", "dst": "10.9.9.9", "service": "tcp/443", "verbose": True},
        )
    ]


def test_zone_query_needs_src_and_dst(recorded):
    assert server.zone_query("4thealth", "", "10.0.0.1")["error_code"] == "bad_request"
    assert server.zone_query("4thealth", "1.1.1.1", "x" * 5000)["error_code"] == "bad_request"
    assert recorded == []


def test_list_zones_pages(recorded):
    first = server.list_zones("4thealth", limit=100)
    assert first["total"] == 250 and first["returned"] == 100 and first["next_offset"] == 100
    last = server.list_zones("4thealth", offset=200, limit=100)
    assert last["returned"] == 50 and last["next_offset"] is None
    assert last["total_subnets"] == 9
    huge = server.list_zones("4thealth", limit=10_000)
    assert huge["returned"] == 250  # capped at MAX_PAGE, which is above 250


def test_list_zone_policies(recorded):
    page = server.list_zone_policies("4thealth")
    assert page["total"] == 3 and page["items"][0] == {"index": 0}


def test_log_usage_validation_and_body(recorded):
    assert server.log_usage("root", [], 5)["error_code"] == "bad_request"
    assert server.log_usage("root", ["fw1"], 0)["error_code"] == "bad_request"
    assert server.log_usage("root", ["fw1"], 5, days=61)["error_code"] == "bad_request"
    assert server.log_usage("root", ["fw"] * 51, 5)["error_code"] == "bad_request"
    assert recorded == []
    server.log_usage("root", [" fw1 ", "fw2"], 12, days=3)
    assert recorded == [
        (
            "4tlog",
            "POST",
            "/external/api/log-usage",
            {"adom": "root", "devices": ["fw1", "fw2"], "policyid": 12, "days": 3},
        )
    ]


def test_token_scope_blocks_other_apps(recorded, caller):
    caller({"f5health"})
    assert server.executive_summary("chkhealth")["error_code"] == "app_not_allowed"
    assert server.executive_summary("f5health")["app"] == "f5health"
    apps = {a["app"]: a for a in server.list_apps()["apps"]}
    assert apps["f5health"]["allowed"] and not apps["chkhealth"]["allowed"]
    assert [c[0] for c in recorded] == ["f5health"]


def test_unconfigured_app(write_apps):
    result = server.executive_summary("f5health")
    assert result["error_code"] == "not_configured"
    assert "GATEWAY_TOKEN_F5HEALTH" in result["error"]


def test_app_error_reaches_claude_without_secrets(recorded, monkeypatch):
    def failing(app, ep, body=None, transport=None):
        raise client.GatewayError(
            "app_auth_failed", "The app refused the gateway's token for it", 401
        )

    monkeypatch.setattr(client, "call", failing)
    result = server.executive_summary("4tlog")
    assert result == {
        "error": "The app refused the gateway's token for it",
        "error_code": "app_auth_failed",
    }


def test_unexpected_error_is_generic(recorded, monkeypatch):
    def boom(app, ep, body=None, transport=None):
        raise RuntimeError("secret-4tlog leaked in a message")

    monkeypatch.setattr(client, "call", boom)
    result = server.executive_summary("4tlog")
    assert result == {"error": "Unexpected error (RuntimeError)", "error_code": "internal_error"}


def test_audit_line_has_no_arguments_or_tokens(recorded, capsys):
    server.zone_query("4thealth", "10.66.77.88", "192.0.2.55", "tcp/8443")
    server.log_usage("SECRET-ADOM", ["fw-hq-01"], 7)
    err = capsys.readouterr().err
    lines = [json.loads(line) for line in err.splitlines() if line.startswith("{")]
    assert [line["tool"] for line in lines] == ["zone_query", "log_usage"]
    assert lines[0]["app"] == "4thealth" and lines[0]["outcome"] == "ok"
    for secret in ("10.66.77.88", "192.0.2.55", "8443", "SECRET-ADOM", "fw-hq-01", "secret-"):
        assert secret not in err


def test_demo_mode_answers_without_apps(monkeypatch):
    monkeypatch.setenv("GATEWAY_DEMO", "true")
    assert server.executive_summary("f5health")["summary"]["demo"] is True
    assert server.list_zones("4thealth")["total"] == 3
    assert (
        server.zone_query("4thealth", "10.10.1.5", "10.50.2.9")["result"]["results"][0]["verdict"]
        == "ALLOWED"
    )
    assert len(server.log_usage("root", ["fw1", "fw2"], 4)["result"]["devices"]) == 2
    listing = server.list_apps()
    assert listing["demo"] is True and all(a["configured"] for a in listing["apps"])


def test_every_tool_is_marked_read_only():
    import asyncio

    tools = asyncio.run(server.mcp.list_tools())
    assert {t.name for t in tools} == {
        "list_apps",
        "executive_summary",
        "list_zones",
        "list_zone_policies",
        "zone_query",
        "log_usage",
    }
    for t in tools:
        assert t.annotations.read_only_hint is True
        assert "path" not in t.input_schema.get("properties", {})
        assert "url" not in t.input_schema.get("properties", {})
