#!/usr/bin/env python3
"""Bound Crush tool output and record wow compact packets.

PostToolUse payloads vary by Crush version.  Accept the common result fields and
always emit a bounded JSON response.  Compact hooks are opt-in through the
``hook_event_name``/``hook_event``/``event``/``tool_name`` payload field or the
``--pre-compact``/``--post-compact`` argv selector; ordinary non-wow tool calls
remain a no-op.
"""

import glob
import json
import os
import sys
import time
from pathlib import Path

MAX_OUTPUT_CHARS = 24000
MAX_OUTPUT_LINES = 300
PAGE_CHARS = 4000


def emit(value):
    print(json.dumps(value, ensure_ascii=False))


def session_id(payload):
    return str(os.environ.get("CRUSH_SESSION_ID", "") or payload.get("session_id", ""))


def result_text(payload):
    for key in ("tool_response", "tool_output", "output", "stdout", "stderr", "result", "content"):
        value = payload.get(key)
        if value is None:
            continue
        if isinstance(value, str):
            return value
        if isinstance(value, dict):
            for inner in ("text", "output", "content", "stdout", "stderr"):
                if inner in value:
                    return result_text({inner: value[inner]})
        return json.dumps(value, ensure_ascii=False)
    tool_result = payload.get("tool_result")
    if tool_result is not None:
        return result_text({"result": tool_result})
    return ""


def bounded_preview(text):
    lines = text.splitlines()
    truncated = len(text) > MAX_OUTPUT_CHARS or len(lines) > MAX_OUTPUT_LINES
    if not truncated:
        return text, False, 0
    # Keep both dimensions bounded; the next page starts at this character.
    preview = text[:MAX_OUTPUT_CHARS]
    if len(lines) > MAX_OUTPUT_LINES:
        preview = "\n".join(lines[:MAX_OUTPUT_LINES])[:MAX_OUTPUT_CHARS]
    return preview, True, len(preview)


def compact_kind(payload):
    for key in ("hook_event_name", "hook_event", "event", "tool_name"):
        value = str(payload.get(key, ""))
        if value in ("PreCompact", "PostCompact"):
            return value
    if "--pre-compact" in sys.argv[1:]:
        return "PreCompact"
    if "--post-compact" in sys.argv[1:] or "--compact" in sys.argv[1:]:
        return "PostCompact"
    return ""


def wow_run_dir(payload):
    """Resolve the matching wow run directory from the payload or active state."""
    run_dir = str(payload.get("run_dir") or payload.get("tool_input", {}).get("run_dir", ""))
    sid = session_id(payload)
    if not sid:
        return None
    candidates = [Path(run_dir)] if run_dir else [Path(name).parent for name in sorted(glob.glob("/tmp/wow-*/state.json"))]
    for path in candidates:
        state = path / "state.json"
        if not state.is_file():
            continue
        try:
            data = json.loads(state.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        aliases = {str(data.get(key, "")) for key in ("sid", "session_id", "crush_session_id")}
        aliases.discard("")
        if sid in aliases or any(sid.endswith("-" + item) for item in aliases if item):
            return path
    return None


def packet_path(value):
    if isinstance(value, dict):
        for key in ("packet", "packet_path"):
            item = value.get(key)
            if isinstance(item, str) and item:
                return item
        for child in value.values():
            found = packet_path(child)
            if found:
                return found
    elif isinstance(value, list):
        for child in value:
            found = packet_path(child)
            if found:
                return found
    return ""


def record_compact(payload, kind):
    run_dir = wow_run_dir(payload)
    if run_dir is None:
        emit({})
        return
    packet = packet_path(payload.get("tool_input", {})) or packet_path(payload)
    packet_exists = Path(packet).is_file() if packet else False
    if kind == "PreCompact" and not packet_exists:
        emit({"decision": "deny", "reason": "wow PreCompact requires an explicit packet path"})
        raise SystemExit(2)
    record = {
        "ts": int(time.time()),
        "session_id": session_id(payload),
        "event": kind,
        "packet": packet or None,
        "tool_name": payload.get("tool_name", ""),
    }
    raw = run_dir / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    with (raw / "crush-compact-packets.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    emit({"context": "wow compact packet recorded: " + (packet or "no packet supplied")})


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        emit({})
        return
    kind = compact_kind(payload)
    if kind:
        record_compact(payload, kind)
        return
    tool_name = str(payload.get("tool_name", "") or os.environ.get("CRUSH_TOOL_NAME", ""))
    if tool_name not in ("bash", "view", "grep"):
        emit({})
        return
    text = result_text(payload)
    if not text:
        emit({})
        return
    preview, truncated, offset = bounded_preview(text)
    if not truncated:
        emit({})
        return
    message = (
        "[crush-output-cap] output exceeded the bounded preview "
        f"({len(text)} chars, {len(text.splitlines())} lines); showing at most "
        f"{MAX_OUTPUT_CHARS} chars/{MAX_OUTPUT_LINES} lines. "
        f"Pagination offset={offset}; page_size={PAGE_CHARS}; request offset/limit "
        "pagination for the next page."
    )
    suffix = "\n\n[Pagination required] Request the next page with offset/limit."
    updated = preview[: max(0, MAX_OUTPUT_CHARS - len(suffix))] + suffix
    emit({"updated_output": updated, "context": message})


if __name__ == "__main__":
    main()
