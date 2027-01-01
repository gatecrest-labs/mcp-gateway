# Contributor Notes

The Gatecrest MCP gateway is one read-only MCP server in front of the Gatecrest apps'
`/external/api/` endpoints (4tLog, 4tHealth, 4tHealth+, chkHealth, f5Health).

## Layout

- `mcp_gateway/catalog.py`: the allow-list of apps and endpoints. Every tool routes through it.
- `mcp_gateway/server.py`: the MCP tools. `mcp_gateway/client.py`: the HTTP call to an app.
- `mcp_gateway/auth.py`: gateway bearer tokens and the caller's app scope.
- `mcp_gateway/http_app.py`: streamable HTTP app with the bearer check and `/healthz`.
- `mcp_gateway/audit.py`: one log line per tool call.
- `charts/mcp-gateway/`: Helm chart, same shape as the other Gatecrest charts.

## Commands

```bash
uv sync
uv run ruff check . && uv run ruff format --check .
uv run pytest -q
GATEWAY_DEMO=true uv run python -m mcp_gateway --http   # no apps needed
```

## Rules

- Keep it read-only: new endpoints go in `catalog.py` with a test, and no tool takes a path,
  URL or method from the caller.
- Never log tool arguments, tokens, user names or app answers; never return a stack trace.
- App tokens only come from the environment.
- Update CHANGELOG.md and the docs with each change.
