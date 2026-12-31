#!/usr/bin/env python3
"""Enforce wow session state in Crush PreToolUse hook payloads.

Non-wow calls are no-ops.  Wow calls must carry a session-bound, hash-valid
MCP payload; denied calls emit JSON and exit 2.  No hook is bypassed.
"""

import glob
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any


def as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return {str(key): item for key, item in value.items()}
    return {}


def as_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    return []


def emit(decision: str = "none", reason: str = "") -> None:
    result: dict[str, str] = {"decision": decision}
    if reason:
        result["reason"] = reason
    print(json.dumps(result))


def deny(reason: str) -> None:
    emit("deny", reason)
    raise SystemExit(2)


def canonical_hash(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def session_id(payload: dict[str, Any]) -> str:
    value = os.environ.get("CRUSH_SESSION_ID", "") or str(payload.get("session_id", ""))
    return value.strip()


def load_state(run_dir: Path) -> dict[str, Any]:
    try:
        data = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return as_dict(data)


def state_matches(state: dict[str, Any], sid: str) -> bool:
    if not state:
        return False
    aliases = {str(state.get("sid", "")), str(state.get("session_id", "")), str(state.get("crush_session_id", ""))}
    aliases.discard("")
    return sid in aliases or any(sid.endswith("-" + item) for item in aliases if item)


def resolve_state(payload: dict[str, Any], sid: str) -> tuple[Path, dict[str, Any]]:
    if not sid:
        return Path(""), {}
    explicit = str(
        payload.get("run_dir", "")
        or as_dict(payload.get("tool_input")).get("run_dir", "")
        or os.environ.get("CRUSH_WOW_RUN_DIR", "")
        or os.environ.get("WOW_RUN_DIR", "")
    )
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    else:
        for name in glob.glob("/tmp/wow-*/state.json"):
            candidates.append(Path(name).parent)
    for run_dir in candidates:
        state = load_state(run_dir)
        if state and state_matches(state, sid):
            return run_dir, state
        # A full Crush slug can end in the short wow sid; a node id can end in
        # the run-bus slug.  Only accept an explicit path match in that case.
        if explicit and state and (run_dir.name == "wow-" + sid or run_dir.name.startswith("wow-" + sid + "-")):
            return run_dir, state
    return Path(""), {}


def nested_dicts(value: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    if isinstance(value, dict):
        found.append(as_dict(value))
        for item in value.values():
            found.extend(nested_dicts(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(nested_dicts(item))
    return found


def session_aliases(state: dict[str, Any], sid: str) -> set[str]:
    aliases = {sid}
    for key in ("sid", "session_id", "crush_session_id"):
        value = str(state.get(key, ""))
        if value:
            aliases.add(value)
    return aliases


def valid_payload(payload: dict[str, Any], tool_input: dict[str, Any], state: dict[str, Any], sid: str) -> tuple[bool, str]:
    aliases = session_aliases(state, sid)
    embedded = as_dict(tool_input.get("payload"))
    source = embedded if embedded else tool_input
    session_values = [str(source.get(key, "")) for key in ("session_id", "sid")]
    session_values.extend(str(item.get(key, "")) for item in nested_dicts(source) for key in ("session_id", "sid") if item.get(key) is not None)
    if any(value and value not in aliases for value in session_values):
        return False, "payload session does not match CRUSH_SESSION_ID/state.json"
    expected = str(tool_input.get("payload_hash", "") or payload.get("payload_hash", "") or source.get("payload_hash", ""))
    if expected:
        hashed = embedded if embedded else source.get("payload", source)
        if canonical_hash(hashed) != expected:
            return False, "payload hash mismatch"
        return True, ""
    # A wow MCP payload is explicitly marked and session-bound; raw hand-written
    # tool arguments are not accepted as state updates.
    markers = [str(source.get(key, "")) for key in ("mcp_tool", "tool", "action", "payload_type")]
    markers.extend(str(item.get(key, "")) for item in nested_dicts(source) for key in ("mcp_tool", "tool", "action", "payload_type"))
    if any(value.startswith("wow_") for value in markers) and any(value in aliases for value in session_values):
        return True, ""
    return False, "wow state update requires a valid wow_ MCP payload and payload_hash"


def validate_todos(tool_input: dict[str, Any], sid: str, state: dict[str, Any], hook_payload: dict[str, Any]) -> None:
    ok, reason = valid_payload(hook_payload, tool_input, state, sid)
    if not ok:
        deny(reason)
    items = as_list(tool_input.get("todos"))
    if not items:
        embedded = as_dict(tool_input.get("payload"))
        items = as_list(embedded.get("todos"))
    if not items:
        deny("wow todos payload must contain a todos array")
    required = ("content", "status", "active_form")
    statuses = {"pending", "in_progress", "completed"}
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            deny(f"todos[{index}] is not an object")
        entry = as_dict(item)
        missing = [key for key in required if key not in entry]
        if missing:
            deny(f"todos[{index}] missing required key(s): {', '.join(missing)}")
        if entry["status"] not in statuses:
            deny(f"todos[{index}].status is invalid")


def tracked_resume(tool_input: dict[str, Any], state: dict[str, Any], sid: str) -> bool:
    aliases = session_aliases(state, sid)
    ids = [str(tool_input.get(key, "")) for key in ("resume_id", "request_id")]
    ids.extend(str(item.get("resume_id", "")) for item in nested_dicts(tool_input) if item.get("resume_id") is not None)
    tracked = nested_dicts(state.get("retries", [])) + nested_dicts(state.get("resume", [])) + nested_dicts(state.get("retry", []))
    for item in tracked:
        if str(item.get("session_id", "") or item.get("sid", "")) not in aliases:
            continue
        resume = str(item.get("resume_id", "")) or str(item.get("request_id", ""))
        if resume and resume in ids:
            return True
    return False


def active_waves(state: dict[str, Any]) -> list[str]:
    names: list[str] = []
    for key in ("active_wave_ids", "awaiting_reports"):
        for item in as_list(state.get(key)):
            if isinstance(item, dict):
                names.append(str(item.get("id", "")) or str(item.get("wave_id", "")))
            else:
                names.append(str(item))
    for task in as_list(state.get("tasks")):
        entry = as_dict(task)
        if entry.get("status") == "in_progress" and entry.get("awaiting_report") is True:
            names.append(str(entry.get("id", "")))
    return [name for name in names if name]


def valid_closeout(tool_input: dict[str, Any], state: dict[str, Any], sid: str) -> bool:
    aliases = session_aliases(state, sid)
    supplied = nested_dicts(tool_input)
    for record in supplied:
        session = str(record.get("session_id", "") or record.get("sid", ""))
        if session and session not in aliases:
            continue
        receipt = record.get("receipt") or record.get("packet") or record.get("packet_path")
        if not isinstance(receipt, str) or not receipt:
            continue
        if str(record.get("status", "closeout")).lower() in ("closeout", "completed", "wow_closeout"):
            return True
    return False


def main() -> None:
    try:
        raw_payload = json.load(sys.stdin)
    except Exception:
        emit()
        return
    payload = as_dict(raw_payload)
    sid = session_id(payload)
    if not sid:
        emit()
        return
    run_dir, state = resolve_state(payload, sid)
    if not state:
        # No matching wow state means this is a non-wow call.
        emit()
        return
    tool_name = str(payload.get("tool_name", "") or os.environ.get("CRUSH_TOOL_NAME", ""))
    tool_input = as_dict(payload.get("tool_input"))
    if tool_name == "todos":
        validate_todos(tool_input, sid, state, payload)
    elif tool_name == "agent_send":
        ok, reason = valid_payload(payload, tool_input, state, sid)
        if not ok:
            deny(reason)
        if not tracked_resume(tool_input, state, sid):
            deny("agent_send requires a tracked resume_id in active state.json")
    elif tool_name == "agent_status":
        check_in = str(tool_input.get("check_in", "") or tool_input.get("timer", "")).lower()
        if check_in in ("true", "timer", "check_in", "1"):
            emit()
            return
        if active_waves(state) or any(as_dict(task).get("status") == "in_progress" for task in as_list(state.get("tasks"))):
            deny("agent_status denied while a wow wave/task is active; only wow_wave_done/completion clears it")
    elif tool_name == "Completion":
        status = str(tool_input.get("status", "") or tool_input.get("completion", "")).lower()
        if status == "completed" and not valid_closeout(tool_input, state, sid):
            deny("completed Completion requires a valid same-session wow_closeout receipt")
    emit()


if __name__ == "__main__":
    main()
