#!/usr/bin/env python3
"""PostToolUse nudge: keep the agent's `todos` list current during work.

Counts tool calls per session. Every THRESHOLD non-todos calls, injects a
reminder into the tool-result context. Any `todos` call resets the counter,
so the nudge only appears while the list is being neglected.

Complements /usr/local/bin/crush-todos-guard.py (which validates todos
shape/policy at PreToolUse) by enforcing todos *freshness* — prose-only
rules in AGENTS.md proved unreliable for this, so enforcement is now
deterministic: the reminder lands in context during work, not just at
session start.
"""

import json
import os
import sys

THRESHOLD = 8

REMINDER = (
    "TODO DISCIPLINE CHECK: several tool calls have happened without a todos "
    "update. If the current task has a todo list, reconcile it NOW before "
    "continuing: mark every finished task completed and the next one "
    "in_progress. Deferring todo updates to the end of a task is a violation "
    "even when the final list state is correct. If this task needs no todo "
    "list, ignore this message."
)


def state_path(session_id: str) -> str:
    safe = "".join(c for c in session_id if c.isalnum() or c in "-_")
    return f"/tmp/crush-todo-nudge-{safe or 'default'}.count"


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}

    session_id = str(
        os.environ.get("CRUSH_SESSION_ID", "")
        or payload.get("session_id", "")
        or "default"
    )
    path = state_path(session_id)

    if "--cleanup" in sys.argv[1:]:
        try:
            os.remove(path)
        except OSError:
            pass
        print("{}")
        return

    tool_name = str(
        payload.get("tool_name", "") or os.environ.get("CRUSH_TOOL_NAME", "")
    )

    if "todo" in tool_name.lower():
        # Arm/reset the counter whenever the agent touches its todo list.
        try:
            with open(path, "w") as fh:
                fh.write("0")
        except OSError:
            pass
        print("{}")
        return

    # Only nudge sessions that have actually initialized a todo list.
    try:
        with open(path) as fh:
            raw = fh.read().strip()
        if not raw.isdigit():
            print("{}")
            return
        count = int(raw)
    except (OSError, ValueError):
        print("{}")
        return

    count += 1
    if count >= THRESHOLD:
        try:
            with open(path, "w") as fh:
                fh.write("0")
        except OSError:
            pass
        print(json.dumps({"context": REMINDER}))
    else:
        try:
            with open(path, "w") as fh:
                fh.write(str(count))
        except OSError:
            pass
        print("{}")


if __name__ == "__main__":
    main()