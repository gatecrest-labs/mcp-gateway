"""One log line per tool call, with nothing in it that should stay private.

Each line records the tool, the app, the outcome, the app's HTTP status, how
long it took and the caller's token id. It never records tool arguments (IP
addresses, device names, ADOMs), tokens, user names or the app's answer.
Lines go to stderr as JSON, so stdio stays clean for MCP and a container
platform collects them.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone


def log_call(
    *,
    tool: str,
    app: str | None,
    outcome: str,
    status: int | None,
    started: float,
    caller_id: str,
) -> None:
    line = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "event": "tool_call",
        "tool": tool,
        "app": app,
        "outcome": outcome,
        "status": status,
        "ms": int((time.monotonic() - started) * 1000),
        "caller": caller_id,
    }
    print(json.dumps(line), file=sys.stderr, flush=True)


def log_event(event: str, **fields: object) -> None:
    """A non-tool event (start-up, refused request). Callers pass only safe fields."""
    line = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "event": event}
    line.update(fields)
    print(json.dumps(line), file=sys.stderr, flush=True)
