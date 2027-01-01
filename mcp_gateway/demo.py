"""Sample answers for GATEWAY_DEMO=true. Synthetic: no real names or addresses.

Shapes follow each app's real /external/api responses, trimmed to the fields
a reader needs, so a demo conversation looks like a live one.
"""

from __future__ import annotations

from typing import Any

from mcp_gateway import catalog

_ZONES = {
    "zones": [
        {
            "name": "Corp-Users",
            "domain": "corp",
            "is_shared": False,
            "description": "Office user subnets",
            "subnets": ["10.10.0.0/16"],
            "children": [],
            "parents": [],
        },
        {
            "name": "DC-Servers",
            "domain": "dc",
            "is_shared": False,
            "description": "Data center server subnets",
            "subnets": ["10.50.0.0/16"],
            "children": [],
            "parents": [],
        },
        {
            "name": "OT-Control",
            "domain": "ot",
            "is_shared": False,
            "description": "Control network (no direct IT access)",
            "subnets": ["172.20.0.0/16"],
            "children": [],
            "parents": [],
        },
    ],
    "total_subnets": 3,
}

_POLICIES = [
    {
        "index": 0,
        "src": "Corp-Users",
        "dst": "DC-Servers",
        "action": "allow",
        "services": "tcp/443",
    },
    {"index": 1, "src": "Corp-Users", "dst": "OT-Control", "action": "deny", "services": "any"},
    {
        "index": 2,
        "src": "DC-Servers",
        "dst": "OT-Control",
        "action": "exception",
        "services": "any",
    },
]


def _zone_query(body: dict | None) -> dict:
    body = body or {}
    return {
        "demo": True,
        "results": [
            {
                "src": body.get("src", ""),
                "dst": body.get("dst", ""),
                "service": body.get("service", "") or "any",
                "src_zone": "Corp-Users",
                "dst_zone": "DC-Servers",
                "verdict": "ALLOWED",
                "policy_index": 0,
            }
        ],
    }


_SUMMARIES: dict[str, dict] = {
    "4tlog": {
        "faz_online": 2,
        "faz_total": 2,
        "threats": {"critical_24h": 3, "high_24h": 41},
        "status": "ok",
    },
    "4thealth-plus": {
        "hygiene_score": 87,
        "version_compliance_pct": 92.5,
        "firewall_online_count": 38,
        "firewalls_total": 40,
        "pending_config_diff_count": 2,
        "status": "ok",
    },
    "chkhealth": {
        "gateways_total": 12,
        "gateways_ok": 11,
        "management_ok": True,
        "status": "warning",
    },
    "f5health": {
        "devices_total": 4,
        "devices_ok": 3,
        "pools_down": 1,
        "certificates_expiring_30d": 2,
        "status": "warning",
    },
}


def answer(app_id: str, capability: str, body: dict | None = None) -> Any:
    if capability == catalog.EXECUTIVE_SUMMARY:
        return {"demo": True, **_SUMMARIES[app_id]}
    if capability == catalog.ZONE_LIST:
        return _ZONES
    if capability == catalog.ZONE_POLICIES:
        return _POLICIES
    if capability == catalog.ZONE_QUERY:
        return _zone_query(body)
    if capability == catalog.LOG_USAGE:
        body = body or {}
        return {
            "demo": True,
            "adom": body.get("adom", ""),
            "policyid": body.get("policyid"),
            "days": body.get("days"),
            "devices": [
                {"device": d, "sessions": 1200 + i * 37, "bytes": 52_000_000 + i * 9_000}
                for i, d in enumerate(body.get("devices") or [])
            ],
        }
    raise KeyError(capability)
