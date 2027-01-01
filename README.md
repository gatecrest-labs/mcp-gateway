<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo-dark.svg">
  <img alt="mcpGateway logo" src="logo.svg" width="240">
</picture>

# Gatecrest MCP gateway

One MCP server that gives Claude read-only access to every Gatecrest app in one place:
4tLog, 4tHealth, 4tHealth+, chkHealth and f5Health.

Instead of adding a separate MCP server for each app (each with its own device credentials),
you add this gateway once. It calls each app's existing **external API** (the bearer-token API
the apps already serve to 4tExecutive), so it never holds a firewall, FortiManager, Check Point
or BIG-IP credential. It holds one API token per app, and nothing it offers can change an app
or a device.

> Note: This is an independent open-source project and is not affiliated with, endorsed by, or
> supported by Fortinet, Check Point or F5. Product names are trademarks of their owners.

## Tools

| Tool | Apps | What it answers |
|---|---|---|
| `list_apps` | all | Which apps the gateway can reach and which tools each supports. Call it first. |
| `executive_summary` | 4tLog, 4tHealth+, chkHealth, f5Health | The fleet health summary 4tExecutive shows |
| `list_zones` | 4tHealth, 4tHealth+ | Zones in the segmentation policy, with subnets (paged) |
| `list_zone_policies` | 4tHealth, 4tHealth+ | Zone-to-zone policies in order (paged) |
| `zone_query` | 4tHealth, 4tHealth+ | Verdict for source, destination and service flows |
| `log_usage` | 4tLog | Traffic that matched one policy, from FortiAnalyzer logs |

Every tool is marked read-only. No tool takes a URL, a path or a method: each one maps to a
fixed endpoint in [`mcp_gateway/catalog.py`](mcp_gateway/catalog.py), the gateway's whole
allow-list. 4tExecutive has no external API yet, and 4tAnalyst is already a set of MCP servers
of its own, so neither is behind the gateway in this version.

## Quick start (demo, no apps needed)

```bash
uv sync
GATEWAY_DEMO=true uv run python -m mcp_gateway            # stdio
```

Add it to Claude Code:

```bash
claude mcp add gatecrest --env GATEWAY_DEMO=true -- uv --directory "$PWD" run python -m mcp_gateway
```

Then ask Claude something like "Which Gatecrest apps can you reach?" or "Would 10.10.1.5 to
10.50.2.9 on tcp/443 be allowed?".

## Connecting real apps

1. In each app, turn on its external API and make a token for the gateway:
   - 4tLog: `uv run python manage_api_tokens.py enable` and `... create mcp-gateway`
   - 4tHealth and 4tHealth+: Admin → External API
   - chkHealth and f5Health: set `EXECUTIVE_API_TOKEN` (32 characters or more)
2. Copy `apps.example.json` to `apps.json` and keep only your apps.
3. Copy `.env.example` to `.env` and fill in `GATEWAY_TOKEN_<APP>` for each app.

An app listed in `apps.json` without its token is left out, so the gateway never calls an app it
cannot authenticate to. See [docs/configuration.md](docs/configuration.md) for every setting.

## Running over HTTP (for a shared or GKE deployment)

```bash
uv run python manage_tokens.py create "my-laptop" --apps f5health chkhealth   # prints the token once
uv run python -m mcp_gateway --http          # http://0.0.0.0:8200/mcp, health at /healthz
```

Every request to `/mcp` needs `Authorization: Bearer gcgw_...`. Each gateway token lists the
apps it may reach (`--apps`; all apps by default), so a token handed to one client can be
limited. Only hashes are stored. [docs/connecting-claude.md](docs/connecting-claude.md) shows the
Claude Code and Claude Desktop settings.

For Kubernetes, the [Helm chart](charts/mcp-gateway/README.md) matches the charts in the other
Gatecrest apps.

## Security

- Read-only by construction: fixed endpoint list, only `GET` plus the two search `POST`s, no
  redirects followed, answers capped at 8 MB.
- App tokens come only from the environment and are never logged or returned.
- One JSON log line per tool call (tool, app, outcome, status, time, token id) with no
  arguments, IP addresses, device names, tokens or user names in it.
- Errors reach Claude as short codes and messages, never stack traces.

More in [SECURITY.md](SECURITY.md) and [docs/design.md](docs/design.md).

## Development

```bash
uv sync
uv run ruff check . && uv run ruff format --check .
uv run pytest -q
```
