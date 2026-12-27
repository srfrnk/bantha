#!/usr/bin/env python3
"""PostToolUse hook: deliver due session timers and background command results."""

import importlib.util
import json
import os
import sys
from pathlib import Path


def load_timer_mcp():
    mcp_path = Path(
        os.environ.get("CRUSH_TIMER_MCP")
        or (Path(__file__).resolve().parent.parent / "mcp" / "timer-mcp.py")
    )
    if not mcp_path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("timer_mcp", mcp_path)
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
    if any(k in tool_name for k in ("set_timer", "cancel_timer", "list_timers")):
        print("{}")
        return

    project_dir = (
        os.environ.get("CRUSH_PROJECT_DIR")
        or os.environ.get("CLAUDE_PROJECT_DIR")
        or os.environ.get("CRUSH_CWD")
    )
    if project_dir and os.path.isdir(project_dir):
        os.chdir(project_dir)

    mcp = load_timer_mcp()
    if mcp is None:
        print("{}")
        return

    notices = mcp.consume_due_timers()
    if not notices:
        print("{}")
        return

    lines = []
    for n in notices:
        line = f"[Timer '{n['name']}' @ {n['timestamp']} (run #{n['runs']})] {n['message']}"
        if n.get("output"):
            line += f"\nOutput:\n{n['output']}"
        lines.append(line)

    print(json.dumps({"context": "\n\n".join(lines)}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("{}")
