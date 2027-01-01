"""What the gateway can reach: every app, and every app endpoint it may call.

This file is the gateway's whole allow-list. A tool can only call an endpoint
listed here, with the method listed here. No tool takes a path, a URL or a
method from Claude, so nothing can be passed through to an app that is not
named below. Every endpoint below is read-only in its app:

* ``GET`` endpoints only read caches or files.
* The two ``POST`` endpoints (``zone/query`` and ``log-usage``) are searches:
  they take a JSON question and change nothing.

Adding an endpoint means adding an ``Endpoint`` here, a tool in ``tools.py``
and a test; keep it read-only.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Endpoint:
    capability: str
    method: str  # "GET" or "POST"
    path: str  # always under /external/api/


@dataclass(frozen=True)
class AppKind:
    app_id: str
    display_name: str
    description: str
    endpoints: tuple[Endpoint, ...]


EXECUTIVE_SUMMARY = "executive_summary"
ZONE_QUERY = "zone_query"
ZONE_LIST = "zone_list"
ZONE_POLICIES = "zone_policies"
LOG_USAGE = "log_usage"

_SUMMARY = Endpoint(EXECUTIVE_SUMMARY, "GET", "/external/api/executive/summary")
_ZONE = (
    Endpoint(ZONE_QUERY, "POST", "/external/api/zone/query"),
    Endpoint(ZONE_LIST, "GET", "/external/api/zone/zones"),
    Endpoint(ZONE_POLICIES, "GET", "/external/api/zone/policies"),
)

APPS: dict[str, AppKind] = {
    kind.app_id: kind
    for kind in (
        AppKind(
            "4tlog",
            "4tLog",
            "FortiAnalyzer logs: fleet health summary and per-policy traffic from FAZ logs",
            (_SUMMARY, Endpoint(LOG_USAGE, "POST", "/external/api/log-usage")),
        ),
        AppKind(
            "4thealth",
            "4tHealth",
            "FortiManager zone segmentation policy: zones, policies and flow checks",
            _ZONE,
        ),
        AppKind(
            "4thealth-plus",
            "4tHealth+",
            "FortiManager health, rule hygiene and zone segmentation policy",
            (*_ZONE, _SUMMARY),
        ),
        AppKind(
            "chkhealth",
            "chkHealth",
            "Check Point management and gateway health summary",
            (_SUMMARY,),
        ),
        AppKind(
            "f5health",
            "f5Health",
            "F5 BIG-IP health summary: devices, pools, certificates and advisories",
            (_SUMMARY,),
        ),
    )
}


def endpoint(app_id: str, capability: str) -> Endpoint | None:
    kind = APPS.get(app_id)
    if kind is None:
        return None
    for ep in kind.endpoints:
        if ep.capability == capability:
            return ep
    return None


def apps_with(capability: str) -> list[str]:
    return [a for a, kind in APPS.items() if endpoint(a, capability) is not None]
