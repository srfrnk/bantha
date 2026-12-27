---
name: timers
description: Create, list, and cancel on-demand session timers for periodic timestamped progress updates or background scheduled commands.
---

# Session Timers

Use the `timer` MCP (`set_timer`, `list_timers`, `cancel_timer`) whenever a task benefits from periodic check-ins or scheduled background commands.

## When to use
- **Periodic progress reporting:** On long-running tasks (builds, evals, large refactors, audits) where the user asked for or benefits from timestamped updates every N minutes, call `set_timer(name="progress", interval_seconds=300, message="Report concise progress with this timestamp")`.
- **Background polling / scheduled checks:** Pass `command` to `set_timer` to run a shell command on schedule even while idle. Output is logged with timestamps to `.crush/timer-logs/<name>.log` and surfaced on your next tool call.
- **One-shot reminders:** Set `repeat=false` (or `max_runs=1`).

## Hygiene
- Cancel timers with `cancel_timer` when the task finishes so they don't keep firing unnecessarily.
- Timers are session-scoped and stop automatically when Crush exits.
