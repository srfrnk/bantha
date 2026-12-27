#!/usr/bin/env python3
"""Minimal stdio MCP server for on-demand session timers and background commands.

State is stored in `.crush/timers.json` inside the project root so the
`PostToolUse` hook (`crush-timer-hook.py`) can surface due reminders and
background command outputs without duplicating state logic.
"""

import fcntl
import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

TOOLS = [
    {
        "name": "set_timer",
        "description": (
            "Create or update a session timer. Without `command`, injects a timestamped "
            "reminder into your context via PostToolUse whenever the interval elapses. "
            "With `command`, also runs the shell command on schedule in the background "
            "(even while idle), logs timestamped output to `.crush/timer-logs/<name>.log`, "
            "and surfaces the latest result on the next PostToolUse."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Short unique timer name (e.g. 'progress', 'poll-build').",
                },
                "interval_seconds": {
                    "type": "number",
                    "description": "Interval in seconds (minimum 5).",
                },
                "message": {
                    "type": "string",
                    "description": "Reminder or instruction delivered when the timer fires.",
                },
                "repeat": {
                    "type": "boolean",
                    "description": "If true (default), fire repeatedly; if false, fire once.",
                },
                "command": {
                    "type": "string",
                    "description": "Optional shell command to run in the background on each tick.",
                },
                "max_runs": {
                    "type": "integer",
                    "description": "Optional maximum number of firings before auto-cancelling.",
                },
            },
            "required": ["name", "interval_seconds", "message"],
        },
    },
    {
        "name": "list_timers",
        "description": "List all active and completed session timers with next fire times and run counts.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "cancel_timer",
        "description": "Cancel a timer by name, or cancel all timers with all=true.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Timer name to cancel."},
                "all": {"type": "boolean", "description": "If true, cancel all timers."},
            },
        },
    },
]


def now_str(ts: float | None = None) -> str:
    dt = datetime.fromtimestamp(ts if ts is not None else time.time(), tz=timezone.utc).astimezone()
    return dt.strftime("%Y-%m-%d %H:%M:%S %Z")


def find_project_dir(start: str | Path | None = None) -> Path:
    cur = Path(start or os.getcwd()).resolve()
    for parent in (cur, *cur.parents):
        if (parent / ".crush").is_dir():
            return parent
    return cur


def timers_file(project_dir: Path | None = None) -> Path:
    root = project_dir or find_project_dir()
    crush_dir = root / ".crush"
    crush_dir.mkdir(parents=True, exist_ok=True)
    return crush_dir / "timers.json"


def _locked_update(project_dir: Path | None, fn):
    path = timers_file(project_dir)
    lock_path = path.with_suffix(".lock")
    with open(lock_path, "a+") as lf:
        fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
        try:
            if path.is_file():
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                except Exception:
                    data = {"timers": {}}
            else:
                data = {"timers": {}}
            if not isinstance(data, dict) or not isinstance(data.get("timers"), dict):
                data = {"timers": {}}
            result, changed = fn(data)
            if changed:
                tmp = path.with_suffix(".tmp")
                tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
                tmp.replace(path)
            return result
        finally:
            fcntl.flock(lf.fileno(), fcntl.LOCK_UN)


def _advance_timer(t: dict, now: float) -> None:
    t["runs"] = int(t.get("runs", 0)) + 1
    t["last_fired_at"] = now
    max_runs = t.get("max_runs")
    if not t.get("repeat", True) or (isinstance(max_runs, int) and t["runs"] >= max_runs):
        t["active"] = False
        t["next_fire_at"] = None
    else:
        interval = max(5.0, float(t.get("interval_seconds", 60)))
        nxt = float(t.get("next_fire_at") or now) + interval
        if nxt <= now:
            nxt = now + interval
        t["next_fire_at"] = nxt


def handle_set_timer(args: dict, project_dir: Path | None = None) -> dict:
    name = "".join(c for c in str(args.get("name") or "").strip() if c.isalnum() or c in "-_")
    if not name:
        return {"error": "name must be a non-empty alphanumeric/dash/underscore string"}
    try:
        interval = float(args.get("interval_seconds"))
    except (TypeError, ValueError):
        return {"error": "interval_seconds must be a number"}
    if interval < 5:
        return {"error": "interval_seconds must be at least 5"}
    message = str(args.get("message") or "").strip()
    if not message:
        return {"error": "message must be non-empty"}
    repeat = bool(args.get("repeat", True))
    command = str(args.get("command") or "").strip() or None
    max_runs = args.get("max_runs")
    if max_runs is not None:
        try:
            max_runs = int(max_runs)
            if max_runs < 1:
                return {"error": "max_runs must be >= 1"}
        except (TypeError, ValueError):
            return {"error": "max_runs must be an integer"}

    now = time.time()
    entry = {
        "name": name,
        "interval_seconds": interval,
        "message": message,
        "repeat": repeat,
        "command": command,
        "max_runs": max_runs,
        "active": True,
        "runs": 0,
        "created_at": now,
        "next_fire_at": now + interval,
        "last_fired_at": None,
        "last_output": None,
        "pending_notice": False,
    }

    def _op(data):
        data["timers"][name] = entry
        return entry, True

    saved = _locked_update(project_dir, _op)
    return {
        "ok": True,
        "timer": {
            "name": saved["name"],
            "interval_seconds": saved["interval_seconds"],
            "repeat": saved["repeat"],
            "has_command": bool(saved["command"]),
            "next_fire_at": now_str(saved["next_fire_at"]),
        },
    }


def _format_remaining(seconds: float) -> str:
    sec = max(0, int(round(seconds)))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m}m {s}s"
    if m:
        return f"{m}m {s}s"
    return f"{s}s"


def handle_list_timers(project_dir: Path | None = None) -> dict:
    now = time.time()

    def _op(data):
        items = []
        for t in data["timers"].values():
            nxt = t.get("next_fire_at")
            rem = max(0.0, float(nxt) - now) if (t.get("active") and nxt is not None) else None
            items.append({
                "name": t["name"],
                "active": bool(t.get("active")),
                "interval_seconds": t.get("interval_seconds"),
                "repeat": t.get("repeat", True),
                "runs": t.get("runs", 0),
                "max_runs": t.get("max_runs"),
                "message": t.get("message"),
                "has_command": bool(t.get("command")),
                "remaining_seconds": round(rem, 1) if rem is not None else None,
                "remaining": _format_remaining(rem) if rem is not None else None,
                "next_fire_at": now_str(nxt) if nxt else None,
                "last_fired_at": now_str(t["last_fired_at"]) if t.get("last_fired_at") else None,
            })
        return items, False

    return {"now": now_str(now), "timers": _locked_update(project_dir, _op)}


def handle_cancel_timer(args: dict, project_dir: Path | None = None) -> dict:
    cancel_all = bool(args.get("all", False))
    name = str(args.get("name") or "").strip()
    if not cancel_all and not name:
        return {"error": "Provide 'name' or set 'all': true"}

    def _op(data):
        if cancel_all:
            count = len(data["timers"])
            data["timers"] = {}
            return {"ok": True, "cancelled": count}, count > 0
        if name not in data["timers"]:
            return {"error": f"Timer '{name}' not found"}, False
        del data["timers"][name]
        return {"ok": True, "cancelled": name}, True

    return _locked_update(project_dir, _op)


def consume_due_timers(project_dir: Path | None = None) -> list[dict]:
    """Called by PostToolUse hook: collect due reminder timers and unread background command results."""
    now = time.time()

    def _op(data):
        notices = []
        changed = False
        for t in data["timers"].values():
            if t.get("pending_notice"):
                notices.append({
                    "name": t["name"],
                    "message": t["message"],
                    "timestamp": now_str(t.get("last_fired_at") or now),
                    "runs": t.get("runs", 0),
                    "output": t.get("last_output"),
                })
                t["pending_notice"] = False
                changed = True
                continue
            if not t.get("active") or t.get("command"):
                continue
            nxt = t.get("next_fire_at")
            if nxt is not None and now >= float(nxt):
                _advance_timer(t, now)
                notices.append({
                    "name": t["name"],
                    "message": t["message"],
                    "timestamp": now_str(now),
                    "runs": t["runs"],
                    "output": None,
                })
                changed = True
        return notices, changed

    return _locked_update(project_dir, _op)


def _run_background_worker(project_dir: Path) -> None:
    """Background thread: runs scheduled `command` timers even while Crush is idle."""
    logs_dir = project_dir / ".crush" / "timer-logs"
    while True:
        time.sleep(1.0)
        now = time.time()
        due: list[tuple[str, str]] = []

        def _pick(data):
            changed = False
            for t in data["timers"].values():
                if not t.get("active") or not t.get("command"):
                    continue
                nxt = t.get("next_fire_at")
                if nxt is not None and now >= float(nxt):
                    due.append((t["name"], t["command"]))
                    _advance_timer(t, now)
                    changed = True
            return None, changed

        try:
            _locked_update(project_dir, _pick)
        except Exception:
            continue

        for name, cmd in due:
            ts = now_str()
            try:
                proc = subprocess.run(
                    cmd,
                    shell=True,
                    cwd=str(project_dir),
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                out = (proc.stdout or "") + (proc.stderr or "")
                snippet = out.strip()[-1000:] or f"(exit {proc.returncode})"
            except Exception as exc:
                snippet = f"(error: {exc})"

            try:
                logs_dir.mkdir(parents=True, exist_ok=True)
                with open(logs_dir / f"{name}.log", "a", encoding="utf-8") as f:
                    f.write(f"[{ts}] {snippet}\n")
            except Exception:
                pass

            def _store(data, _name=name, _snippet=snippet):
                t = data["timers"].get(_name)
                if t is None:
                    return None, False
                t["last_output"] = _snippet
                t["pending_notice"] = True
                return None, True

            try:
                _locked_update(project_dir, _store)
            except Exception:
                pass


def send(msg: dict) -> None:
    sys.stdout.write(json.dumps(msg) + "\n")
    sys.stdout.flush()


def main() -> None:
    project_dir = find_project_dir()
    worker = threading.Thread(target=_run_background_worker, args=(project_dir,), daemon=True)
    worker.start()

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue

        req_id = req.get("id")
        method = req.get("method", "")
        params = req.get("params") or {}
        if req_id is None:
            continue

        if method == "initialize":
            send({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": params.get("protocolVersion", "2024-11-05"),
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "timer", "version": "1.0.0"},
                },
            })
        elif method == "ping":
            send({"jsonrpc": "2.0", "id": req_id, "result": {}})
        elif method == "tools/list":
            send({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            name = params.get("name", "")
            arguments = params.get("arguments") or {}
            if name == "set_timer":
                payload = handle_set_timer(arguments, project_dir)
            elif name == "list_timers":
                payload = handle_list_timers(project_dir)
            elif name == "cancel_timer":
                payload = handle_cancel_timer(arguments, project_dir)
            else:
                send({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Unknown tool: {name}"},
                })
                continue
            send({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(payload)}],
                    "isError": "error" in payload,
                },
            })
        else:
            send({
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            })


if __name__ == "__main__":
    main()
