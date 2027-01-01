# Changelog

All notable changes to this project are listed here.

## [0.1.0] - 2027-01-01

### Added
- First version of the Gatecrest MCP gateway: one read-only MCP server in front of the
  external APIs of 4tLog, 4tHealth, 4tHealth+, chkHealth and f5Health.
- Tools: `list_apps`, `executive_summary`, `list_zones`, `list_zone_policies`, `zone_query`
  and `log_usage`, each routed through a fixed endpoint allow-list (`mcp_gateway/catalog.py`).
- stdio transport for Claude Code and Claude Desktop, and stateless streamable HTTP (`/mcp`)
  behind gateway bearer tokens with per-token app scope (`manage_tokens.py`).
- Demo mode (`GATEWAY_DEMO=true`) with sample answers.
- Privacy-safe audit log: one JSON line per tool call with no arguments, tokens or user names.
- Dockerfile, Helm chart for GKE (`charts/mcp-gateway`), CI, Dependabot and the shared
  security checks (secret scan and dependency review; CodeQL waits until the repository is
  public, since a private repository needs GitHub Advanced Security for it).
