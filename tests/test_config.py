import pytest

from mcp_gateway import config


def test_app_without_token_is_left_out(write_apps, monkeypatch):
    write_apps(
        {
            "4tlog": {"base_url": "https://4tlog.example"},
            "f5health": {"base_url": "https://f5.example"},
        }
    )
    monkeypatch.setenv("GATEWAY_TOKEN_F5HEALTH", "x" * 40)
    apps = config.load_apps()
    assert list(apps) == ["f5health"]
    assert apps["f5health"].base_url == "https://f5.example"
    assert apps["f5health"].verify_tls is True


def test_token_env_name():
    assert config.token_env_name("4thealth-plus") == "GATEWAY_TOKEN_4THEALTH_PLUS"


@pytest.mark.parametrize(
    "entry, fragment",
    [
        ({"base_url": "http://4tlog.example"}, "plain http"),
        ({"base_url": "https://u:p@4tlog.example"}, "user"),
        ({"base_url": "https://4tlog.example/api"}, "no path"),
        ({"base_url": "ftp://4tlog.example"}, "URL with a host"),
        ({}, "required"),
    ],
)
def test_bad_base_url_is_refused(write_apps, entry, fragment):
    write_apps({"4tlog": entry})
    with pytest.raises(config.ConfigError, match=fragment):
        config.load_apps()


def test_plain_http_allowed_when_asked(write_apps, monkeypatch):
    write_apps(
        {"4tlog": {"base_url": "http://4tlog.4tlog.svc:8100/", "allow_http": True, "timeout": 999}}
    )
    monkeypatch.setenv("GATEWAY_TOKEN_4TLOG", "t" * 40)
    app = config.load_apps()["4tlog"]
    assert app.base_url == "http://4tlog.4tlog.svc:8100"
    assert app.timeout == config.MAX_TIMEOUT


def test_unknown_app_refused(write_apps):
    write_apps({"4tfoo": {"base_url": "https://x.example"}})
    with pytest.raises(config.ConfigError, match="unknown app"):
        config.load_apps()


def test_config_error_never_shows_the_token(write_apps, monkeypatch):
    monkeypatch.setenv("GATEWAY_TOKEN_4TLOG", "supersecret-token-value")
    write_apps({"4tlog": {"base_url": "http://x.example"}})
    with pytest.raises(config.ConfigError) as exc:
        config.load_apps()
    assert "supersecret" not in str(exc.value)


def test_missing_file_means_no_apps():
    assert config.load_apps() == {}
