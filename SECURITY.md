# Security

Please report vulnerabilities privately through GitHub's "Report a vulnerability" on this
repository rather than in a public issue.

Design notes:

- Read-only by construction: the gateway only calls the endpoints listed in
  `mcp_gateway/catalog.py`, with their fixed method, and no tool accepts a path, URL or method.
- The gateway holds no device credentials, only each app's external API token, read from the
  environment and never logged or returned.
- Redirects are not followed, so an app token is only ever sent to the configured app.
- HTTP access needs a gateway bearer token; only SHA-256 hashes are stored (file mode 600), and
  each token is limited to the apps it lists.
- Logs hold the tool, app, outcome, status, duration and token id only.
- Keep TLS verification on for apps outside the cluster (use `ca_bundle` for an internal CA),
  and serve the HTTP transport behind TLS.
