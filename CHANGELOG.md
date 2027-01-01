# Changelog

All notable changes to this project are listed here.

## [Unreleased]

### Added
- The mcpGateway logo, in light and dark, at the top of the README.

### Changed
- CodeQL now runs on Python and GitHub Actions, as the repository is public.

### Fixed
- Helm chart: a revoked gateway token now stops working without a pod restart. The token file
  was mounted with `subPath`, which Kubernetes never updates.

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
  security checks (secret scan and dependency review).
