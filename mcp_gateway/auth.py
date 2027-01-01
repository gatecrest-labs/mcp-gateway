"""Bearer tokens for the gateway's HTTP transport, and who is calling.

Tokens live in ``GATEWAY_TOKENS_FILE`` (default ``gateway_tokens.json``) as
SHA-256 hashes; the plaintext is printed once by ``manage_tokens.py create``
and never stored. Each token names the apps it may reach (``["*"]`` for all),
so a token handed to one Claude client can be limited to, say, f5Health.

Over stdio there is no token: the person running the process already holds
the app tokens, so every configured app is in scope.
"""

from __future__ import annotations

import contextvars
import hashlib
import hmac
import json
import os
import secrets
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path

from mcp_gateway.catalog import APPS

TOKEN_PREFIX = "gcgw_"  # noqa: S105 - a label, not a secret
_lock = threading.Lock()


@dataclass(frozen=True)
class Caller:
    token_id: str  # "stdio" for the local transport; never the token itself
    apps: frozenset[str] | None  # None = every configured app

    def may_use(self, app_id: str) -> bool:
        return self.apps is None or app_id in self.apps


STDIO_CALLER = Caller("stdio", None)
_caller: contextvars.ContextVar[Caller] = contextvars.ContextVar(
    "gateway_caller", default=STDIO_CALLER
)


def current_caller() -> Caller:
    return _caller.get()


def set_caller(caller: Caller) -> contextvars.Token:
    return _caller.set(caller)


def reset_caller(token: contextvars.Token) -> None:
    _caller.reset(token)


def tokens_file() -> Path:
    return Path(os.environ.get("GATEWAY_TOKENS_FILE", "gateway_tokens.json"))


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def _load(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return []
    tokens = data.get("tokens") if isinstance(data, dict) else None
    return [t for t in tokens if isinstance(t, dict)] if isinstance(tokens, list) else []


def _save(path: Path, tokens: list[dict]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"tokens": tokens}, f, indent=2)
    os.replace(tmp, path)


def _clean_apps(apps: list[str]) -> list[str]:
    if not apps or "*" in apps:
        return ["*"]
    unknown = [a for a in apps if a not in APPS]
    if unknown:
        raise ValueError(f"unknown app(s): {', '.join(unknown)}; known: {', '.join(APPS)}")
    return sorted(set(apps))


def create_token(name: str, apps: list[str], path: Path | None = None) -> tuple[str, dict]:
    path = path or tokens_file()
    raw = TOKEN_PREFIX + secrets.token_urlsafe(32)
    record = {
        "id": str(uuid.uuid4()),
        "name": name.strip(),
        "token_hash": _hash(raw),
        "apps": _clean_apps(apps),
        "enabled": True,
    }
    with _lock:
        tokens = _load(path)
        tokens.append(record)
        _save(path, tokens)
    return raw, {k: v for k, v in record.items() if k != "token_hash"}


def list_tokens(path: Path | None = None) -> list[dict]:
    with _lock:
        tokens = _load(path or tokens_file())
    return [{k: v for k, v in t.items() if k != "token_hash"} for t in tokens]


def revoke_token(token_id: str, path: Path | None = None) -> bool:
    path = path or tokens_file()
    with _lock:
        tokens = _load(path)
        remaining = [t for t in tokens if t.get("id") != token_id]
        if len(remaining) == len(tokens):
            return False
        _save(path, remaining)
    return True


def verify(raw: str, path: Path | None = None) -> Caller | None:
    """The caller a presented token belongs to, or None."""
    if not raw or not raw.startswith(TOKEN_PREFIX):
        return None
    presented = _hash(raw)
    match: dict | None = None
    with _lock:
        tokens = _load(path or tokens_file())
    for t in tokens:
        # Compare against every record so timing does not show which matched.
        if hmac.compare_digest(str(t.get("token_hash", "")), presented):
            match = t
    if match is None or match.get("enabled") is False:
        return None
    apps = match.get("apps") or []
    scope = None if "*" in apps else frozenset(a for a in apps if a in APPS)
    return Caller(str(match.get("id", "?")), scope)
