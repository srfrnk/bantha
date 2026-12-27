#!/usr/bin/env python3
"""Minimal stdio MCP server for reading/setting the active Crush session title."""
import json
import sqlite3
import sys
import time
from pathlib import Path

UNTITLED_TITLES = {"", "untitled session", "new session"}

TOOLS = [
    {
        "name": "get_session_title",
        "description": (
            "Read the current Crush session's title from .crush/crush.db and check "
            "whether it is still untitled."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "session_id": {
                    "type": "string",
                    "description": "Optional session ID. Defaults to the most recently updated top-level session.",
                }
            },
        },
    },
    {
        "name": "set_session_title",
        "description": (
            "Set the title of the current Crush session in .crush/crush.db. "
            "Call once when an untitled session has enough context for a clear 4-7 word title."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {
                    "type": "string",
                    "description": "Concise 4-7 word title describing the session's goal.",
                },
                "session_id": {
                    "type": "string",
                    "description": "Optional session ID. Defaults to the most recently updated top-level session.",
                },
            },
            "required": ["title"],
        },
    },
]


def find_crush_db() -> Path:
    cur = Path.cwd().resolve()
    for parent in (cur, *cur.parents):
        candidate = parent / ".crush" / "crush.db"
        if candidate.is_file():
            return candidate
    return cur / ".crush" / "crush.db"


def resolve_session(conn: sqlite3.Connection, session_id: str | None):
    cur = conn.cursor()
    if session_id:
        row = cur.execute(
            "SELECT id, title FROM sessions WHERE id = ?", (session_id,)
        ).fetchone()
        return row
    row = cur.execute(
        "SELECT id, title FROM sessions "
        "WHERE parent_session_id IS NULL OR parent_session_id = '' "
        "ORDER BY updated_at DESC LIMIT 1"
    ).fetchone()
    if row is None:
        row = cur.execute(
            "SELECT id, title FROM sessions ORDER BY updated_at DESC LIMIT 1"
        ).fetchone()
    return row


def count_tool_messages(conn: sqlite3.Connection, session_id: str) -> int:
    try:
        row = conn.execute(
            "SELECT COUNT(*) FROM messages WHERE session_id = ? AND role = 'tool'",
            (session_id,),
        ).fetchone()
        return int(row[0]) if row else 0
    except sqlite3.Error:
        return 0


def handle_get_session_title(args: dict) -> dict:
    db_path = find_crush_db()
    if not db_path.is_file():
        return {"error": f"crush.db not found at {db_path}"}
    conn = sqlite3.connect(str(db_path), timeout=5.0)
    try:
        row = resolve_session(conn, args.get("session_id"))
        if row is None:
            return {"error": "No sessions found in crush.db"}
        sid, title = row[0], row[1] or ""
        return {
            "session_id": sid,
            "title": title,
            "is_untitled": title.strip().lower() in UNTITLED_TITLES,
            "tool_count": count_tool_messages(conn, sid),
        }
    finally:
        conn.close()


def handle_set_session_title(args: dict) -> dict:
    raw = str(args.get("title") or "").strip().strip("\"'`")
    title = " ".join(raw.split())[:80]
    if not title:
        return {"error": "title must be a non-empty string"}
    db_path = find_crush_db()
    if not db_path.is_file():
        return {"error": f"crush.db not found at {db_path}"}
    conn = sqlite3.connect(str(db_path), timeout=5.0)
    try:
        row = resolve_session(conn, args.get("session_id"))
        if row is None:
            return {"error": "No sessions found in crush.db"}
        sid = row[0]
        conn.execute(
            "UPDATE sessions SET title = ?, updated_at = ? WHERE id = ?",
            (title, int(time.time()), sid),
        )
        conn.commit()
        return {"ok": True, "session_id": sid, "title": title}
    finally:
        conn.close()


def send(msg: dict) -> None:
    sys.stdout.write(json.dumps(msg) + "\n")
    sys.stdout.flush()


def main() -> None:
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

        # Notifications have no id and expect no response.
        if req_id is None:
            continue

        if method == "initialize":
            send({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": params.get("protocolVersion", "2024-11-05"),
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "crush-session", "version": "1.0.0"},
                },
            })
        elif method == "ping":
            send({"jsonrpc": "2.0", "id": req_id, "result": {}})
        elif method == "tools/list":
            send({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            name = params.get("name", "")
            arguments = params.get("arguments") or {}
            if name == "get_session_title":
                payload = handle_get_session_title(arguments)
            elif name == "set_session_title":
                payload = handle_set_session_title(arguments)
            else:
                send({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Unknown tool: {name}"},
                })
                continue
            is_error = "error" in payload
            send({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(payload)}],
                    "isError": is_error,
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
