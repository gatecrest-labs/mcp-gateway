# MCP gateway Helm chart

Deploys the Gatecrest MCP gateway to Kubernetes in one command. Built for GKE (Standard or
Autopilot) and the cluster that [gatecrest-labs/terraform-scripts](https://github.com/gatecrest-labs/terraform-scripts)
builds, and works on any cluster.

What it creates: a ConfigMap of settings, a ConfigMap with `apps.json`, a Deployment (stateless,
no disk), a ClusterIP Service, a NetworkPolicy and, if you turn it on, an Ingress. It does
**not** create the Secrets: you make those yourself, so no token is ever in a values file or in
Helm's release history.

## Install

Build and push the image with `scripts/build-push.sh mcp-gateway <branch or tag> <registry>`
from terraform-scripts; it prints the tag.

```bash
helm install mcp-gateway charts/mcp-gateway --namespace mcp-gateway --create-namespace \
  --set image.repository=<registry>/mcp-gateway --set image.tag=<tag>
```

Then follow the notes Helm prints: make a gateway token, load its hash file, and load each
app's API token.

**Let the gateway in.** Each app's chart only lets in traffic from Traefik. Add the gateway's
namespace to each app you connect, for example:

```bash
helm upgrade f5health charts/f5health -n f5health --reuse-values \
  --set 'networkPolicy.allowedClientNamespaces={mcp-gateway}'
```

**Revoking a gateway token:** run `manage_tokens.py revoke <id>` on your copy of
`gateway_tokens.json` and load the file into the Secret again. The pods pick up the change
without a restart, usually within a minute or two. To cut a token off at once, also run
`kubectl -n mcp-gateway rollout restart deployment/mcp-gateway`.

**Demo mode** answers from sample data with no apps and no app tokens. Add
`-f charts/mcp-gateway/values-demo.yaml`. You still need a gateway token.

## Settings

| Setting | What it does |
|---|---|
| `image.repository`, `image.tag` | The image to run. Required. |
| `configFiles.apps.content` | Which apps to reach, and where (`--set-file configFiles.apps.content=apps.json`). |
| `secret.keys` | The app token names printed in the install notes. |
| `replicas` | Pods to run. The gateway is stateless. |
| `ingress.enabled`, `ingress.host` | Serve it through Traefik; also set `env.GATEWAY_ALLOWED_HOSTS`. |

The default `apps.json` points at the in-cluster Services the other Gatecrest charts create
(4tLog, 4tHealth+, chkHealth, f5Health). Leave an app's token out of the secret to leave it out.

## Upgrade, check, remove

```bash
helm upgrade mcp-gateway charts/mcp-gateway -n mcp-gateway --reuse-values --set image.tag=<new tag>
helm lint charts/mcp-gateway --set image.repository=x --set image.tag=y
helm uninstall mcp-gateway -n mcp-gateway
```

**Cost:** running pods are billed for as long as they exist. Check your provider's pricing.
