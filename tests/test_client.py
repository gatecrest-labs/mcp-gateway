import httpx
import pytest

from mcp_gateway import catalog, client
from mcp_gateway.config import AppConfig

APP = AppConfig("4thealth", "https://4th.example", "app-token-123", True, 5.0)
QUERY = catalog.endpoint("4thealth", catalog.ZONE_QUERY)
ZONES = catalog.endpoint("4thealth", catalog.ZONE_LIST)


def _transport(handler):
    return httpx.MockTransport(handler)


def test_sends_only_the_catalog_method_path_and_bearer():
    seen = {}

    def handler(request: httpx.Request):
        seen["method"] = request.method
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["body"] = request.content
        return httpx.Response(200, json={"ok": True})

    assert client.call(APP, QUERY, {"src": "10.0.0.1", "dst": "10.0.0.2"}, _transport(handler)) == {
        "ok": True
    }
    assert seen["method"] == "POST"
    assert seen["url"] == "https://4th.example/external/api/zone/query"
    assert seen["auth"] == "Bearer app-token-123"
    assert b"10.0.0.1" in seen["body"]


def test_get_sends_no_body():
    def handler(request):
        assert request.method == "GET" and request.content == b""
        return httpx.Response(200, json={"zones": []})

    client.call(APP, ZONES, {"ignored": 1}, _transport(handler))


def test_redirect_is_not_followed():
    calls = []

    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(302, headers={"location": "https://evil.example/steal"})

    with pytest.raises(client.GatewayError) as exc:
        client.call(APP, ZONES, None, _transport(handler))
    assert exc.value.code == "redirected"
    assert calls == ["https://4th.example/external/api/zone/zones"]


@pytest.mark.parametrize(
    "status, body, code, text",
    [
        (401, {"error": "Unauthorized"}, "app_auth_failed", "refused"),
        (503, {"error": "External API is disabled"}, "app_unavailable", "disabled"),
        (400, {"error": "src and dst are required"}, "bad_request", "src and dst"),
        (500, {"error": "Traceback (most recent call last)"}, "app_error", "HTTP 500"),
    ],
)
def test_app_errors_map_to_codes(status, body, code, text):
    with pytest.raises(client.GatewayError) as exc:
        client.call(APP, ZONES, None, _transport(lambda r: httpx.Response(status, json=body)))
    assert exc.value.code == code
    assert text in exc.value.message
    assert "Traceback" not in exc.value.message


def test_non_json_answer():
    with pytest.raises(client.GatewayError) as exc:
        client.call(APP, ZONES, None, _transport(lambda r: httpx.Response(200, text="<html>")))
    assert exc.value.code == "bad_response"


def test_oversized_answer_is_cut_off(monkeypatch):
    monkeypatch.setattr(client, "MAX_RESPONSE_BYTES", 100)
    with pytest.raises(client.GatewayError) as exc:
        client.call(APP, ZONES, None, _transport(lambda r: httpx.Response(200, content=b"x" * 500)))
    assert exc.value.code == "too_large"


def test_timeout_and_unreachable_hide_details():
    def slow(request):
        raise httpx.ReadTimeout("read timed out at https://4th.example", request=request)

    def down(request):
        raise httpx.ConnectError("could not connect to 4th.example", request=request)

    with pytest.raises(client.GatewayError) as exc:
        client.call(APP, ZONES, None, _transport(slow))
    assert exc.value.code == "timeout"
    with pytest.raises(client.GatewayError) as exc:
        client.call(APP, ZONES, None, _transport(down))
    assert exc.value.code == "unreachable"
    assert "4th.example" not in exc.value.message


def test_refuses_an_endpoint_outside_external_api():
    bad = catalog.Endpoint("x", "DELETE", "/admin/api/users")
    with pytest.raises(client.GatewayError) as exc:
        client.call(APP, bad, None, _transport(lambda r: httpx.Response(200, json={})))
    assert exc.value.code == "not_allowed"
