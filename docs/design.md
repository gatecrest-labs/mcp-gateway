# Design

## Why a gateway

Each Gatecrest app can already answer questions for Claude, but in different ways: f5Health and
chkHealth ship stdio MCP servers that log in to devices directly, 4tAnalyst is a Claude Code
plugin with its own MCP servers, and 4tLog, 4tHealth and 4tHealth+ only have web APIs. Adding
them one by one means one MCP server and one set of device credentials per app on every
computer that runs Claude.

The gateway is one MCP server in front of the apps' **external APIs**, the bearer-token
endpoints under `/external/api/` that 4tExecutive already reads. The apps keep their device
credentials; the gateway only holds one API token per app.

```
Claude (Code, Desktop)
   │  MCP over stdio, or streamable HTTP + gateway token
   ▼
MCP gateway ── fixed allow-list (catalog.py) ──► 4tLog      /external/api/...
                                             ├─► 4tHealth   /external/api/zone/...
                                             ├─► 4tHealth+  /external/api/...
                                             ├─► chkHealth  /external/api/executive/summary
                                             └─► f5Health   /external/api/executive/summary
```

## Routing

`catalog.py` lists each app and the endpoints the gateway may call, grouped by capability
(executive summary, zone list, zone policies, zone query, log usage). Each tool takes an `app`
argument limited, in the tool's schema, to the apps with that capability, so Claude can only
pick a valid pair. Adding an app or an endpoint is one entry there, one tool and a test.

## Read-only

- Only endpoints in the catalog, with the catalog's method. No tool takes a path, URL or method.
- `GET` for everything except the two searches (`zone/query`, `log-usage`), which read only.
- Redirects are not followed, so an app token can't be sent to another host.
- Answers over 8 MB are cut off; lists are paged (up to 500 rows a page).
- Every tool carries the MCP `readOnlyHint`.

## Authentication

- **Gateway to app:** `Authorization: Bearer <app token>`, from `GATEWAY_TOKEN_<APP>` in the
  environment (a Kubernetes Secret in GKE). Never in a file in the repository, never logged.
- **Claude to gateway, stdio:** no token. Whoever runs the process already holds the app tokens.
- **Claude to gateway, HTTP:** `Authorization: Bearer gcgw_...`. Tokens are SHA-256 hashes in
  `gateway_tokens.json` (mode 600), made with `manage_tokens.py`; each lists the apps it may
  reach. A bad or missing token gets 401 before MCP sees the request. `/healthz` is the only
  open path and returns only `{"status": "ok"}`.
- Optional Host and Origin checks (`GATEWAY_ALLOWED_HOSTS`) against DNS rebinding when the
  gateway is reached by a public-looking name.

## Logging

One JSON line on stderr per tool call: time, tool, app, outcome code, the app's HTTP status,
duration and the caller's token id. Tool arguments (IPs, subnets, device names, ADOMs), tokens,
user names and the apps' answers are never logged. Uvicorn's access log is off for the same
reason. Refused requests log only that a request was refused.

## Not in this version

- OAuth for claude.ai custom connectors (static bearer tokens only for now).
- 4tExecutive (no external API) and 4tAnalyst (already its own MCP servers).
- Proxying the apps' own MCP servers or any write action.
- Rate limiting per token.
