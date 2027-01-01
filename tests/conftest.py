import json

import pytest

from mcp_gateway import auth


@pytest.fixture(autouse=True)
def _isolated_env(monkeypatch, tmp_path):
    """Each test gets its own apps and tokens files and no app tokens or demo flag."""
    for key in list(__import__("os").environ):
        if key.startswith("GATEWAY_"):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("GATEWAY_APPS_FILE", str(tmp_path / "apps.json"))
    monkeypatch.setenv("GATEWAY_TOKENS_FILE", str(tmp_path / "gateway_tokens.json"))
    yield


@pytest.fixture
def write_apps(tmp_path):
    def _write(apps: dict) -> None:
        (tmp_path / "apps.json").write_text(json.dumps({"apps": apps}))

    return _write


@pytest.fixture
def caller():
    """Run a block as a caller limited to some apps."""
    tokens = []

    def _as(apps):
        tokens.append(auth.set_caller(auth.Caller("test-token", frozenset(apps))))

    yield _as
    for t in reversed(tokens):
        auth.reset_caller(t)
