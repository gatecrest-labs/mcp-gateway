#!/usr/bin/env python3
"""Create, list and revoke the gateway's bearer tokens (GATEWAY_TOKENS_FILE).

    uv run python manage_tokens.py create "claude-desktop" --apps f5health chkhealth
    uv run python manage_tokens.py list
    uv run python manage_tokens.py revoke <id>

The plaintext token is printed once; only its hash is kept.
"""

from __future__ import annotations

import argparse
import sys

from mcp_gateway import auth


def main() -> None:
    parser = argparse.ArgumentParser(description="Gatecrest MCP gateway token management")
    sub = parser.add_subparsers(dest="command", required=True)
    p_create = sub.add_parser("create", help="create a token")
    p_create.add_argument("name", help="a label, such as the client it is for")
    p_create.add_argument(
        "--apps", nargs="+", default=["*"], help="apps the token may reach (default: all)"
    )
    sub.add_parser("list", help="list tokens")
    p_revoke = sub.add_parser("revoke", help="revoke a token by id")
    p_revoke.add_argument("token_id")
    args = parser.parse_args()

    if args.command == "create":
        try:
            raw, record = auth.create_token(args.name, args.apps)
        except ValueError as exc:
            print(exc, file=sys.stderr)
            sys.exit(2)
        print(f"Token created: {record['name']} (id={record['id']}, apps={record['apps']})")
        print(f"Plaintext (shown once): {raw}")
    elif args.command == "list":
        tokens = auth.list_tokens()
        if not tokens:
            print("No tokens configured.")
        for t in tokens:
            print(f"{t['id']}  {t['name']:<24} apps={','.join(t['apps'])} enabled={t['enabled']}")
    elif not auth.revoke_token(args.token_id):
        print(f"Token {args.token_id!r} not found.", file=sys.stderr)
        sys.exit(1)
    else:
        print(f"Token {args.token_id!r} revoked.")


if __name__ == "__main__":
    main()
