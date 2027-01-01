# Connecting Claude

## Claude Code, gateway on your computer (stdio)

```bash
claude mcp add gatecrest -- uv --directory /path/to/mcp-gateway run python -m mcp_gateway
```

The gateway reads `apps.json` and `.env` from that folder. Add `--env GATEWAY_DEMO=true` to try
it with sample data.

## Claude Code, shared gateway (HTTP)

```bash
claude mcp add --transport http gatecrest https://mcp.example.internal/mcp \
  --header "Authorization: Bearer gcgw_..."
```

With no ingress, `kubectl port-forward svc/mcp-gateway 8200:8200` and use
`http://localhost:8200/mcp`.

## Claude Desktop (stdio)

In Settings → Developer → Edit Config, add:

```json
{
  "mcpServers": {
    "gatecrest": {
      "command": "uv",
      "args": ["--directory", "/path/to/mcp-gateway", "run", "python", "-m", "mcp_gateway"]
    }
  }
}
```

Keep the app tokens in the folder's `.env` rather than in this file.

## Claude.ai custom connectors

Custom connectors on claude.ai expect OAuth, and this version uses static bearer tokens, so
use Claude Code or Claude Desktop for now. OAuth is on the list in [design.md](design.md).

## Try it

- "Which Gatecrest apps can you reach?"
- "Give me the f5Health and chkHealth summaries side by side."
- "Would 10.10.1.5 to 10.50.2.9 on tcp/443 be allowed in 4tHealth+?"
- "How much traffic hit policy 42 on fw-hq-01 in ADOM root over the last 7 days?"
