# Configuration

## apps.json

`GATEWAY_APPS_FILE` (default `apps.json`) lists the apps and where they are. It holds no
secrets.

```json
{
  "apps": {
    "4tlog": {"base_url": "https://4tlog.example.internal"},
    "f5health": {"base_url": "http://f5health.f5health.svc:8100", "allow_http": true}
  }
}
```

| Key | Meaning |
|---|---|
| `base_url` | The app's root address, with no path. Required. |
| `allow_http` | Allow a plain `http://` address (for in-cluster Service names only). |
| `verify_tls` | `false` turns off certificate checks. Avoid; use `ca_bundle` instead. |
| `ca_bundle` | Path to a CA file for an internal certificate authority. |
| `timeout` | Seconds to wait for the app (1 to 120, default 30). |

App ids: `4tlog`, `4thealth`, `4thealth-plus`, `chkhealth`, `f5health`.

## Environment

| Variable | Meaning |
|---|---|
| `GATEWAY_TOKEN_<APP>` | The app's external API token, e.g. `GATEWAY_TOKEN_4THEALTH_PLUS`. An app without one is left out. |
| `GATEWAY_APPS_FILE` | Path to apps.json. |
| `GATEWAY_TOKENS_FILE` | Path to the gateway's token hashes (HTTP only). Default `gateway_tokens.json`. |
| `GATEWAY_DEMO` | `true` answers from sample data and contacts nothing. |
| `GATEWAY_HOST`, `GATEWAY_PORT` | HTTP bind address and port (default `0.0.0.0:8200`). |
| `GATEWAY_ALLOWED_HOSTS` | Comma-separated Host values clients use; turns on DNS-rebinding checks. |
| `GATEWAY_ALLOWED_ORIGINS` | Comma-separated Origin values allowed with those checks. |
| `GATEWAY_TRUSTED_PROXIES` | Proxies whose X-Forwarded headers are trusted (default `127.0.0.1`). |

## Gateway tokens

```bash
uv run python manage_tokens.py create "claude-code-laptop" --apps 4thealth-plus f5health
uv run python manage_tokens.py list
uv run python manage_tokens.py revoke <id>
```

The token is printed once. Leave out `--apps` for a token that reaches every app.
