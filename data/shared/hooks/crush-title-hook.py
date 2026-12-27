#!/usr/bin/env python3
"""PostToolUse hook: nudge Crush to title untitled top-level sessions.

Reuses `handle_get_session_title` from `~/.shared/mcp/crush-session-mcp.py` so
all `.crush/crush.db` metadata logic stays in one place. No counters, no temp
state files.
"""

import importlib.util
import json
import os
import sys
from pathlib import Path

def is_nudge_point(n: int) -> bool:
    return isinstance(n, int) and n >= 2 and (n & (n - 1)) == 0

NUDGE_UNTITLED = (
    "[Session Titling] This top-level session is still untitled. "
    "If the user's goal is now clear, call the `crush-session` MCP tool "
    "`set_session_title` with a concise 4-7 word title matching the "
    "user's language (no quotes, markdown, or trailing punctuation). "
    "If the goal is not yet clear, wait for a later turn."
)

NUDGE_REFINE = (
    "[Session Titling] Current session title is \"{title}\". "
    "If the user's real goal is now clearer or has shifted, update it with "
    "`set_session_title` (4-7 words, user's language, no quotes, markdown, "
    "or trailing punctuation); otherwise leave it as is."
)


def load_session_mcp():
    mcp_path = Path(
        os.environ.get("CRUSH_SESSION_MCP")
        or (Path(__file__).resolve().parent.parent / "mcp" / "crush-session-mcp.py")
    )
    if not mcp_path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("crush_session_mcp", mcp_path)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> None:
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
    except Exception:
        payload = {}

    tool_name = str(payload.get("tool_name") or os.environ.get("CRUSH_TOOL_NAME") or "")
    if "set_session_title" in tool_name:
        print("{}")
        return

    project_dir = (
        os.environ.get("CRUSH_PROJECT_DIR")
        or os.environ.get("CLAUDE_PROJECT_DIR")
        or os.environ.get("CRUSH_CWD")
    )
    if project_dir and os.path.isdir(project_dir):
        os.chdir(project_dir)

    mcp = load_session_mcp()
    if mcp is None:
        print("{}")
        return

    session_id = payload.get("session_id") or os.environ.get("CRUSH_SESSION_ID") or None
    info = mcp.handle_get_session_title({"session_id": session_id})
    tool_count = info.get("tool_count")
    if not is_nudge_point(tool_count):
        print("{}")
        return
    if info.get("is_untitled") is True:
        print(json.dumps({"context": NUDGE_UNTITLED}))
    elif info.get("title"):
        print(json.dumps({"context": NUDGE_REFINE.format(title=info["title"])}))
    else:
        print("{}")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("{}")
