import json
import os
import stat

import pytest

from mcp_gateway import auth


def test_create_verify_revoke(tmp_path):
    raw, record = auth.create_token("desktop", ["f5health", "chkhealth"])
    assert raw.startswith("gcgw_") and "token_hash" not in record
    stored = json.loads(auth.tokens_file().read_text())
    assert raw not in json.dumps(stored)  # only the hash is kept
    assert stat.S_IMODE(os.stat(auth.tokens_file()).st_mode) == 0o600

    caller = auth.verify(raw)
    assert caller.token_id == record["id"]
    assert caller.apps == frozenset({"f5health", "chkhealth"})
    assert caller.may_use("f5health") and not caller.may_use("4tlog")

    assert auth.verify(raw + "x") is None
    assert auth.verify("not-a-gateway-token") is None
    assert auth.verify("") is None

    assert auth.revoke_token(record["id"]) is True
    assert auth.verify(raw) is None
    assert auth.revoke_token(record["id"]) is False


def test_star_means_every_app():
    raw, _ = auth.create_token("all", ["*"])
    assert auth.verify(raw).apps is None


def test_disabled_token_refused():
    raw, record = auth.create_token("off", [])
    data = json.loads(auth.tokens_file().read_text())
    data["tokens"][0]["enabled"] = False
    auth.tokens_file().write_text(json.dumps(data))
    assert auth.verify(raw) is None


def test_unknown_app_refused():
    with pytest.raises(ValueError, match="unknown app"):
        auth.create_token("bad", ["4tfoo"])


def test_list_hides_hashes():
    auth.create_token("a", ["4tlog"])
    assert all("token_hash" not in t for t in auth.list_tokens())
