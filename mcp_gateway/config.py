"""Gateway settings.

Non-secret settings come from the apps file (``GATEWAY_APPS_FILE``, default
``apps.json``)::

    {
      "apps": {
        "4tlog": {"base_url": "https://4tlog.example.internal"},
        "f5health": {"base_url": "http://f5health.f5health.svc:8100", "allow_http": true}
      }
    }

Each app's API token is a secret, so it only comes from the environment:
``GATEWAY_TOKEN_<APP>``, with the app id upper-cased and ``-`` turned into
``_`` (``GATEWAY_TOKEN_4TLOG``, ``GATEWAY_TOKEN_4THEALTH_PLUS``). It is never
read from a file, logged or returned by a tool.

``GATEWAY_DEMO=true`` answers from built-in sample data and contacts nothing.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from mcp_gateway.catalog import APPS

DEFAULT_TIMEOUT = 30.0
MAX_TIMEOUT = 120.0


class ConfigError(ValueError):
    """The apps file is wrong. The message never holds a secret."""


@dataclass(frozen=True)
class AppConfig:
    app_id: str
    base_url: str
    token: str
    verify_tls: bool | str  # True, False, or a CA bundle path
    timeout: float


def token_env_name(app_id: str) -> str:
    return "GATEWAY_TOKEN_" + app_id.upper().replace("-", "_")


def demo_mode() -> bool:
    return os.environ.get("GATEWAY_DEMO", "").strip().lower() in ("1", "true", "yes")


def apps_file() -> Path:
    return Path(os.environ.get("GATEWAY_APPS_FILE", "apps.json"))


def _check_url(app_id: str, raw: object, allow_http: bool) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise ConfigError(f"{app_id}: base_url is required")
    url = raw.strip().rstrip("/")
    parts = urlsplit(url)
    if parts.scheme not in ("https", "http") or not parts.hostname:
        raise ConfigError(f"{app_id}: base_url must be an http(s) URL with a host")
    if parts.scheme == "http" and not allow_http:
        raise ConfigError(
            f"{app_id}: base_url is plain http; use https, or set allow_http for an "
            "in-cluster address"
        )
    if parts.username or parts.password or parts.query or parts.fragment:
        raise ConfigError(f"{app_id}: base_url must not hold a user, query or fragment")
    if parts.path not in ("", "/"):
        raise ConfigError(f"{app_id}: base_url must be the app's root, with no path")
    return url


def load_apps(path: Path | None = None) -> dict[str, AppConfig]:
    """Every app in the apps file that also has its token set.

    An app listed without a token is left out, so the gateway never calls an
    app it cannot authenticate to.
    """
    path = path or apps_file()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"{path.name} is not valid JSON ({type(exc).__name__})") from None
    apps = data.get("apps") if isinstance(data, dict) else None
    if not isinstance(apps, dict):
        raise ConfigError(f'{path.name} must be an object with an "apps" object')

    loaded: dict[str, AppConfig] = {}
    for app_id, entry in apps.items():
        if app_id not in APPS:
            raise ConfigError(f"unknown app {app_id!r}; known apps: {', '.join(APPS)}")
        if not isinstance(entry, dict):
            raise ConfigError(f"{app_id}: settings must be an object")
        url = _check_url(app_id, entry.get("base_url"), bool(entry.get("allow_http")))
        verify: bool | str = True
        if entry.get("verify_tls") is False:
            verify = False
        elif isinstance(entry.get("ca_bundle"), str) and entry["ca_bundle"].strip():
            verify = entry["ca_bundle"].strip()
        try:
            timeout = float(entry.get("timeout", DEFAULT_TIMEOUT))
        except (TypeError, ValueError):
            raise ConfigError(f"{app_id}: timeout must be a number of seconds") from None
        timeout = min(max(timeout, 1.0), MAX_TIMEOUT)
        token = os.environ.get(token_env_name(app_id), "").strip()
        if not token:
            continue
        loaded[app_id] = AppConfig(app_id, url, token, verify, timeout)
    return loaded
