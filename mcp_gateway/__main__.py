"""Run the gateway.

python -m mcp_gateway                 # stdio, for Claude Desktop or Claude Code
python -m mcp_gateway --http          # streamable HTTP on 0.0.0.0:8200 (/mcp)
"""

from __future__ import annotations

import argparse
import os

from mcp_gateway import __version__, audit, config


def main() -> None:
    parser = argparse.ArgumentParser(prog="mcp_gateway", description=__doc__)
    parser.add_argument("--http", action="store_true", help="serve streamable HTTP")
    parser.add_argument("--host", default=os.environ.get("GATEWAY_HOST", "0.0.0.0"))  # noqa: S104
    parser.add_argument("--port", type=int, default=int(os.environ.get("GATEWAY_PORT", "8200")))
    args = parser.parse_args()

    try:
        configured = sorted(config.load_apps())
    except config.ConfigError as exc:
        configured = []
        audit.log_event("config_error", detail=str(exc))
    audit.log_event(
        "start",
        version=__version__,
        transport="http" if args.http else "stdio",
        demo=config.demo_mode(),
        apps=configured,
    )

    if args.http:
        import uvicorn

        from mcp_gateway.http_app import create_app

        uvicorn.run(
            create_app(),
            host=args.host,
            port=args.port,
            proxy_headers=True,
            forwarded_allow_ips=os.environ.get("GATEWAY_TRUSTED_PROXIES", "127.0.0.1"),
            access_log=False,  # the audit line covers each call without client details
            server_header=False,
        )
    else:
        from mcp_gateway.server import mcp

        mcp.run("stdio")


if __name__ == "__main__":
    main()
