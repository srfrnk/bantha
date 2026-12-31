#!/usr/bin/env python3
"""Stdio MCP server owning deterministic, session-scoped way-of-work state.

This is the sole writer of the per-session bus. State transitions are atomic,
completed nodes are append-only history, and todos are deterministic projections.
"""
import hashlib
import json
import os
import re
import socket
import sys
import tempfile
import time
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path

try:
    import fcntl
except ImportError:  # pragma: no cover - target sandbox is Linux
    fcntl = None

SKILL_DIR = Path(__file__).resolve().parent.parent / "skills" / "way-of-work"
CONTAINER_SKILL_DIR = "/home/sandbox/.shared/skills/way-of-work"
DEFAULT_BASELINES = SKILL_DIR / "calibration" / "wow-baselines.md"
DEFAULT_HISTORY = SKILL_DIR / "calibration" / "wow-run-history.jsonl"
STATE_VERSION = 2
MAX_K = 3
MAX_K_HEAVY = 2
TODO_ITEM_LIMIT = 12
COMPLETED_TODO_LIMIT = 3

TOOLS = [
    {
        "name": "wow_init",
        "description": "Initialize a full-session bus and atomically create state.json + ledger.md. Heavy/deep workers cap at 2; only very light scouts/probes may use 3. MAX_K=4 is rejected.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "sid8": {"type": "string", "description": "Full session ID; historical name retained."},
                "session_id": {"type": "string"},
                "goal": {"type": "string"},
                "tier": {"type": "string", "enum": ["T1", "T2", "T3"]},
                "risk_hypothesis": {"type": "string"},
                "max_parallel_k": {"type": "integer"},
            },
            "required": ["goal", "tier"],
        },
    },
    {
        "name": "wow_plan_dag",
        "description": "Merge task definitions, validate personas/dependencies/packets, schedule bounded waves, and return todos_payload.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_dir": {"type": "string"},
                "session_id": {"type": "string"},
                "max_parallel_k": {"type": "integer"},
                "nodes": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                            "title": {"type": "string"},
                            "active_title": {"type": "string"},
                            "label": {"type": "string"},
                            "persona": {"type": "string"},
                            "goal": {"type": "string"},
                            "deps": {"type": "array", "items": {"type": "string"}, "default": []},
                            "write_scope": {"type": "array", "items": {"type": "string"}, "default": []},
                            "forbidden_scope": {"type": "string"},
                            "done_check": {"type": "string"},
                            "reads": {"type": "integer"},
                            "edits": {"type": "integer"},
                            "checks": {"type": "integer"},
                            "heavy": {"type": "boolean", "default": False},
                            "deep": {"type": "boolean", "default": False},
                            "est_s": {"type": "integer"},
                            "est_turns": {"type": "integer"},
                            "is_meta": {"type": "boolean"},
                            "required_tools": {"type": "array", "items": {"type": "string"}},
                        },
                        "required": ["id", "title"],
                    },
                },
            },
            "required": ["run_dir", "nodes"],
        },
    },
    {
        "name": "wow_next_wave",
        "description": "Return the next ready wave with dependency, packet, concurrency, independent status, and active-duration metrics.",
        "inputSchema": {
            "type": "object",
            "properties": {"run_dir": {"type": "string"}, "session_id": {"type": "string"}},
            "required": ["run_dir"],
        },
    },
    {
        "name": "wow_wave_start",
        "description": "Start a bounded wave, register all active siblings, and return canonical dispatches, timing, and todos_payload.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_dir": {"type": "string"},
                "session_id": {"type": "string"},
                "node_ids": {"type": "array", "items": {"type": "string"}},
                "task_id": {"type": "string"},
                "resume_id": {"type": "string"},
            },
            "required": ["run_dir"],
        },
    },
    {
        "name": "wow_resume_node",
        "description": "Allocate a stable retry ID/label, register a tracked resume, update DAG/waves/timing/todos, and return an agent_send registration payload.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_dir": {"type": "string"},
                "session_id": {"type": "string"},
                "task_id": {"type": "string"},
                "resume_id": {"type": "string", "description": "Optional existing registration to validate; omit to allocate."},
                "resume_key": {"type": "string"},
                "label": {"type": "string"},
                "goal": {"type": "string"},
                "reason": {"type": "string"},
                "persona": {"type": "string"},
                "deps": {"type": "array", "items": {"type": "string"}},
                "write_scope": {"type": "array", "items": {"type": "string"}},
                "forbidden_scope": {"type": "string"},
                "done_check": {"type": "string"},
                "heavy": {"type": "boolean"},
                "est_s": {"type": "integer"},
                "est_turns": {"type": "integer"},
                "required_tools": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["run_dir", "task_id"],
        },
    },
    {
        "name": "wow_wave_done",
        "description": "Record independent implementation/verification/waiver/resolution fields, append completion history, and derive FPR only from verifier evidence.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_dir": {"type": "string"},
                "session_id": {"type": "string"},
                "task_id": {"type": "string"},
                "outcome": {"type": "string", "enum": ["OK", "PASS", "PARTIAL", "BLOCKED"]},
                "implementation_outcome": {"type": "string", "enum": ["OK", "PASS", "PARTIAL", "BLOCKED"]},
                "implementation_status": {"type": "string", "enum": ["pending", "in_progress", "completed", "blocked"]},
                "verification_outcome": {"type": "string", "enum": ["OK", "PASS", "PARTIAL", "BLOCKED"]},
                "verification_status": {"type": "string", "enum": ["pending", "in_progress", "completed", "blocked"]},
                "verification_report": {"type": "string"},
                "verifier_rejected": {"type": "boolean"},
                "downstream_verifier_rejected": {"type": "boolean"},
                "upstream_claim": {"type": "string", "enum": ["OK", "PASS", "PARTIAL", "BLOCKED"]},
                "waiver_status": {"type": "string", "enum": ["none", "pending", "approved", "rejected", "expired"]},
                "waiver_reason": {"type": "string"},
                "resolution_status": {"type": "string", "enum": ["open", "pending", "resolved", "blocked"]},
                "resolution": {"type": "string"},
                "open_gaps": {"type": "array", "items": {"type": "string"}},
                "resume_ids": {"type": "array", "items": {"type": "string"}},
                "fpr_escapes": {"type": "integer", "default": 0, "description": "Deprecated; ignored in favor of verifier evidence."},
                "scr_conflicts": {"type": "integer", "default": 0},
                "turns_used": {"type": "integer"},
                "idle_s": {"type": "integer", "default": 0},
                "suspended_s": {"type": "integer", "default": 0},
            },
            "required": ["run_dir", "task_id", "outcome"],
        },
    },
    {
        "name": "wow_log_signal",
        "description": "Append a signal/decision and optionally record idle or suspended time while retaining wall-clock evidence.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_dir": {"type": "string"},
                "session_id": {"type": "string"},
                "user_signal": {"type": "string"},
                "decision": {"type": "string"},
                "idle_s": {"type": "integer"},
                "suspended_s": {"type": "integer"},
            },
            "required": ["run_dir"],
        },
    },
    {
        "name": "wow_retro_report",
        "description": "Compute retro metrics with active durations excluding recorded idle/suspended gaps and retaining raw wall time.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_dir": {"type": "string"},
                "session_id": {"type": "string"},
                "baselines_path": {"type": "string"},
                "history_path": {"type": "string"},
                "idle_s": {"type": "integer"},
                "suspended_s": {"type": "integer"},
            },
            "required": ["run_dir"],
        },
    },
    {
        "name": "wow_closeout",
        "description": "Persist retro/history artifacts, issue a same-session closeout receipt, and only then render Completion completed.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_dir": {"type": "string"},
                "session_id": {"type": "string"},
                "domain": {"type": "string"},
                "surprise": {"type": "string"},
                "skill_mutation": {"type": "string"},
                "expected_effect": {"type": "string"},
                "apply_baseline_updates": {"type": "boolean", "default": True},
                "skill_dir": {"type": "string"},
                "history_path": {"type": "string"},
                "idle_s": {"type": "integer"},
                "suspended_s": {"type": "integer"},
            },
            "required": ["run_dir", "domain", "surprise", "skill_mutation", "expected_effect"],
        },
    },
]

META_PERSONA_PREFIXES = ("wow-plan-", "wow-fix-", "wow-evo-")
META_PERSONAS = {"wow-exec-scrum-master.md", "wow-qa-peer-critic.md"}


def parse_baselines(path: Path) -> dict:
    priors = {
        "sec_per_turn_baseline": 14.0,
        "parallel_contention_alpha": 0.25,
        "max_parallel_k_readonly": 4,
        "max_parallel_k_heavy": 2,
        "tier1_e2e_buffer": 1.15,
        "tier2_e2e_buffer": 1.30,
        "tier3_e2e_buffer": 1.45,
    }
    if not path.is_file():
        return {**priors, "max_parallel_k_readonly": MAX_K, "max_parallel_k_heavy": min(MAX_K_HEAVY, priors["max_parallel_k_heavy"])}
    txt = path.read_text(encoding="utf-8")
    for key in list(priors.keys()):
        m = re.search(rf"`{re.escape(key)}`:\s*`([0-9.]+)`", txt)
        if m:
            val = float(m.group(1))
            priors[key] = int(val) if key.startswith("max_parallel_") else val
    priors["max_parallel_k_readonly"] = min(MAX_K, int(priors["max_parallel_k_readonly"]))
    priors["max_parallel_k_heavy"] = min(MAX_K_HEAVY, int(priors["max_parallel_k_heavy"]))
    return priors


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def update_baselines_file(path: Path, updates: dict[str, float]) -> list[str]:
    if not path.is_file() or not updates:
        return []
    txt = path.read_text(encoding="utf-8")
    applied = []
    for key, new_val in updates.items():
        pat = rf"(`{re.escape(key)}`:\s*`)[0-9.]+(`)"
        if re.search(pat, txt):
            txt = re.sub(pat, rf"\g<1>{new_val:.2f}\2", txt, count=1)
            applied.append(f"{key}={new_val:.2f}")
    if applied:
        atomic_write_text(path, txt)
    return applied


def canonical_hash(value: dict) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def verify_skill_line_caps(skill_root: Path) -> list[str]:
    if not skill_root.is_dir():
        return []
    violations = []
    fixed = {"SKILL.md": 50, "calibration/wow-baselines.md": 40}
    for p in sorted(skill_root.rglob("*.md")):
        rel = p.relative_to(skill_root).as_posix()
        cap = fixed.get(rel)
        if rel.startswith("playbooks/"):
            cap = 45
        elif rel.startswith("personas/"):
            cap = 30
        if cap is not None:
            n = len(p.read_text(encoding="utf-8").splitlines())
            if n > cap:
                violations.append(f"{rel}: {n} lines > cap {cap}")
    return violations


def fmt_dur(seconds: float) -> str:
    s = max(0, int(round(seconds)))
    if s < 60:
        return f"{s}s"
    m, rem_s = divmod(s, 60)
    if m < 60:
        return f"{m}m" if rem_s == 0 else f"{m}m{rem_s}s"
    h, rem_m = divmod(m, 60)
    return f"{h}h" if rem_m == 0 else f"{h}h{rem_m}m"


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:32] or "task"


def short_role(persona: str) -> str:
    return persona.removesuffix(".md").removeprefix("wow-")


def is_meta_node(node: dict) -> bool:
    if "is_meta" in node and node["is_meta"] is not None:
        return bool(node["is_meta"])
    p = node.get("persona", "")
    return p in META_PERSONAS or p.startswith(META_PERSONA_PREFIXES)


def scopes_overlap(a: list[str], b: list[str]) -> bool:
    if not a or not b:
        return False
    na = [p.rstrip("/") for p in a if p]
    nb = [p.rstrip("/") for p in b if p]
    return any(pa == pb or pa.startswith(pb + "/") or pb.startswith(pa + "/") for pa in na for pb in nb)


def checked_max_k(value: int) -> tuple[int | None, str | None]:
    try:
        k = int(value)
    except (TypeError, ValueError):
        return None, "MAX_K must be an integer"
    if k < 1:
        return None, "MAX_K must be at least 1"
    if k > MAX_K:
        return None, f"MAX_K={k} exceeds hard cap MAX_K={MAX_K}; reduce it before planning"
    return k, None


def _is_deep_or_heavy(node: dict) -> bool:
    if node.get("heavy", False) or node.get("deep", False):
        return True
    text = " ".join(str(node.get(k, "")) for k in ("persona", "title", "goal", "label")).lower()
    return "deep" in text


def _is_light_scout_or_probe(node: dict) -> bool:
    if _is_deep_or_heavy(node):
        return False
    text = " ".join(str(node.get(k, "")) for k in ("persona", "title", "goal", "label")).lower()
    if "scout" not in text and "probe" not in text:
        return False
    try:
        return int(node.get("est_s", 90)) <= 90 and int(node.get("est_turns", 6)) <= 6
    except (TypeError, ValueError):
        return False


def _wave_cap(candidate: dict, wave: list[dict], cap_ro: int, cap_heavy: int) -> int:
    if _is_deep_or_heavy(candidate) or any(_is_deep_or_heavy(n) for n in wave):
        return min(cap_heavy, MAX_K_HEAVY)
    if _is_light_scout_or_probe(candidate) and all(_is_light_scout_or_probe(n) for n in wave):
        return min(cap_ro, MAX_K)
    return min(cap_ro, MAX_K_HEAVY)


def schedule_waves(nodes: list[dict], max_k_ro: int, max_k_heavy: int, uncapped: bool = False) -> tuple[list[list[str]], str | None]:
    by_id = {n["id"]: n for n in nodes}
    if len(by_id) != len(nodes):
        return [], "Duplicate node ID in DAG"
    for n in nodes:
        for d in n.get("deps", []):
            if d not in by_id:
                return [], f"Unknown dependency '{d}' referenced by '{n['id']}'"
            if d == n["id"]:
                return [], f"Self dependency detected on '{n['id']}'"
    remaining = {n["id"] for n in nodes}
    scheduled: set[str] = set()
    waves: list[list[str]] = []
    cap_ro = min(MAX_K, max(1, int(max_k_ro)))
    cap_heavy = min(MAX_K_HEAVY, max(1, int(max_k_heavy)))
    while remaining:
        ready = [n["id"] for n in nodes if n["id"] in remaining and all(d in scheduled for d in n.get("deps", []))]
        if not ready:
            return [], f"Cycle detected among nodes: {sorted(remaining)}"
        wave: list[str] = []
        for nid in ready:
            cand = by_id[nid]
            if not uncapped:
                cap = _wave_cap(cand, [by_id[w] for w in wave], cap_ro, cap_heavy)
                if len(wave) >= cap:
                    continue
            ws = cand.get("write_scope", [])
            if any(scopes_overlap(ws, by_id[w].get("write_scope", [])) for w in wave):
                continue
            wave.append(nid)
        if not wave:
            wave.append(ready[0])
        waves.append(wave)
        for nid in wave:
            remaining.remove(nid)
            scheduled.add(nid)
    return waves, None


def wave_timer_s(wave_nodes: list[dict], priors: dict, ece: float = 1.0) -> int:
    has_write = any(bool(n.get("write_scope")) or n.get("heavy") for n in wave_nodes)
    k = max(1, len(wave_nodes))
    alpha = float(priors.get("parallel_contention_alpha", 0.25))
    base = max((int(n.get("est_s", 90)) for n in wave_nodes), default=90)
    contended = base * (1.0 + alpha * (k - 1)) if k > 1 else base
    scaled = int(round(contended * (ece if ece > 1.4 else 1.0)))
    return max(60, min(180 if has_write else 90, scaled))


def _normalise_outcome(value) -> str:
    raw = str(value or "OK").upper()
    return "OK" if raw == "PASS" else raw


def _fpr_evidence(t: dict) -> bool:
    """Derive FPR only from explicit downstream rejection of an OK/PASS claim."""
    verification = t.get("verification") or {}
    rejected = bool(
        verification.get("rejected")
        or t.get("verifier_rejected")
        or t.get("downstream_verifier_rejected")
    )
    claim = _normalise_outcome(t.get("upstream_claim") or t.get("outcome"))
    return rejected and claim in ("OK", "PASS")


def _task_status(t: dict) -> str:
    return t.get("status", "pending")


def _dependency_satisfied(task: dict, by_id: dict) -> bool:
    for dep in task.get("deps", []):
        upstream = by_id.get(dep)
        if upstream is None:
            return False
        if task.get("retry_of") == dep:
            if _task_status(upstream) != "completed":
                return False
        else:
            if _task_status(upstream) != "completed" or _normalise_outcome(upstream.get("outcome")) != "OK":
                return False
            if upstream.get("verification", {}).get("status") != "completed":
                return False
            if upstream.get("resolution", {}).get("status") != "resolved":
                return False
    return True


def _new_task(n: dict, run_dir: str, prev: dict | None = None) -> dict:
    prev = prev or {}
    nid = n["id"]
    persona = n.get("persona") or "wow-exec-stage-executor.md"
    role = short_role(persona)
    default_pkt = f"{run_dir}/sync/{nid}-scrum.md" if persona == "wow-exec-scrum-master.md" else f"{run_dir}/handoffs/{nid}-{role}.md"
    if "est_turns" in n and n["est_turns"] is not None:
        est_turns = int(n["est_turns"])
    elif any(k in n for k in ("reads", "edits", "checks")):
        est_turns = int(n.get("reads", 2)) + int(n.get("edits", 0)) + int(n.get("checks", 0)) + 3
    else:
        est_turns = 6
    est_s = int(n.get("_est_s", n.get("est_s", 90)))
    impl = deepcopy(prev.get("implementation") or {})
    ver = deepcopy(prev.get("verification") or {})
    waiver = deepcopy(prev.get("waiver") or {})
    resolution = deepcopy(prev.get("resolution") or {})
    return {
        "id": nid,
        "title": n["title"],
        "active_title": n.get("active_title") or n["title"],
        "label": n.get("label") or n["title"],
        "persona": persona,
        "goal": n.get("goal") or n["title"],
        "deps": list(n.get("deps", [])),
        "write_scope": list(n.get("write_scope", [])),
        "forbidden_scope": n.get("forbidden_scope"),
        "done_check": n.get("done_check"),
        "heavy": bool(n.get("heavy", False)),
        "deep": bool(n.get("deep", False)),
        "est_s": est_s,
        "est_turns": est_turns,
        "is_meta": is_meta_node(n),
        "required_tools": list(n.get("required_tools", [])),
        "write_packet": prev.get("write_packet") or default_pkt,
        "status": prev.get("status", "pending"),
        "outcome": prev.get("outcome"),
        "started_at": prev.get("started_at"),
        "active_started_at": prev.get("active_started_at"),
        "actual_s": prev.get("actual_s"),
        "wall_s": prev.get("wall_s"),
        "turns_used": prev.get("turns_used"),
        "fpr_escape": bool(prev.get("fpr_escape", False)),
        "fpr_escapes": int(prev.get("fpr_escapes", 0)),
        "scr_conflicts": int(prev.get("scr_conflicts", 0)),
        "chs_ok": prev.get("chs_ok", True),
        "packet_lines": prev.get("packet_lines", 0),
        "excluded_idle_s": int(prev.get("excluded_idle_s", 0)),
        "excluded_suspended_s": int(prev.get("excluded_suspended_s", 0)),
        "implementation": {
            "status": impl.get("status", "pending"),
            "outcome": impl.get("outcome"),
            "started_at": impl.get("started_at", prev.get("started_at")),
            "actual_s": impl.get("actual_s", prev.get("actual_s")),
        },
        "verification": {
            "status": ver.get("status", "pending"),
            "outcome": ver.get("outcome"),
            "report": ver.get("report"),
            "rejected": bool(ver.get("rejected", False)),
        },
        "waiver": {
            "status": waiver.get("status", "none"),
            "reason": waiver.get("reason"),
            "receipt": waiver.get("receipt"),
        },
        "resolution": {
            "status": resolution.get("status", "pending"),
            "summary": resolution.get("summary"),
            "resume_ids": list(resolution.get("resume_ids", [])),
            "open_gaps": list(resolution.get("open_gaps", [])),
        },
        "retry_of": n.get("retry_of"),
        "resume_id": n.get("resume_id"),
    }


def ensure_task_fields(t: dict) -> dict:
    if "implementation" not in t:
        old_done = t.get("status") == "completed"
        old_outcome = _normalise_outcome(t.get("outcome")) if old_done else None
        t["implementation"] = {
            "status": "completed" if old_done and old_outcome != "BLOCKED" else ("blocked" if old_done else _task_status(t)),
            "outcome": old_outcome,
            "started_at": t.get("started_at"),
            "actual_s": t.get("actual_s"),
        }
    if "verification" not in t:
        old_done = t.get("status") == "completed"
        old_outcome = _normalise_outcome(t.get("outcome")) if old_done else None
        t["verification"] = {
            "status": "completed" if old_done and old_outcome != "BLOCKED" else ("blocked" if old_done else "pending"),
            "outcome": old_outcome,
            "report": None,
            "rejected": False,
        }
    if "waiver" not in t:
        t["waiver"] = {"status": "none", "reason": None, "receipt": None}
    if "resolution" not in t:
        old_done = t.get("status") == "completed"
        old_outcome = _normalise_outcome(t.get("outcome")) if old_done else None
        t["resolution"] = {
            "status": "resolved" if old_done and old_outcome == "OK" else ("open" if old_done else "pending"),
            "summary": None,
            "resume_ids": [],
            "open_gaps": [] if old_outcome == "OK" else (["verification or implementation requires resolution"] if old_done else []),
        }
    t.setdefault("label", t.get("title", t["id"]))
    t.setdefault("required_tools", [])
    t.setdefault("wall_s", t.get("actual_s"))
    t.setdefault("excluded_idle_s", 0)
    t.setdefault("excluded_suspended_s", 0)
    # Legacy fpr_escapes is not evidence; never promote it to an FPR escape.
    t["fpr_escape"] = _fpr_evidence(t)
    return t


def normalize_state(state: dict) -> dict:
    state["state_version"] = STATE_VERSION
    session = state.get("session_id") or state.get("sid") or "unknown"
    state["session_id"] = session
    state["sid"] = session
    crush_session = os.environ.get("CRUSH_SESSION_ID", "").strip()
    if crush_session:
        state["crush_session_id"] = crush_session
    else:
        state.setdefault("crush_session_id", "")
    state.setdefault("tasks", [])
    for t in state["tasks"]:
        ensure_task_fields(t)
    state.setdefault("history", [])
    state.setdefault("history_seq", len(state["history"]))
    state.setdefault("retry_seq", 0)
    state.setdefault("resume_registrations", {})
    state.setdefault("closeout_receipt", None)
    state.setdefault("todo_payload_hash", None)
    state.setdefault("active_wave_ids", [])
    state.setdefault("awaiting_reports", [])
    state.setdefault("idle_s", 0)
    state.setdefault("suspended_s", 0)
    state["max_parallel_k"] = min(MAX_K, max(1, int(state.get("max_parallel_k", 1))))
    return state


def append_history(state: dict, event_type: str, **data) -> dict:
    seq = int(state.get("history_seq", len(state.get("history", [])))) + 1
    event = {"seq": seq, "type": event_type, "ts": int(time.time()), "session_id": state["session_id"], "state_version": state["state_version"]}
    event.update(deepcopy(data))
    state.setdefault("history", []).append(event)
    state["history_seq"] = seq
    return event


def has_valid_closeout(state: dict) -> bool:
    receipt = state.get("closeout_receipt")
    if not isinstance(receipt, dict):
        return False
    session = state.get("session_id") or state.get("sid")
    return bool(
        receipt.get("session_id") == session
        and receipt.get("sid") == session
        and receipt.get("state_version") == state.get("state_version")
        and receipt.get("run_dir")
    )


def _completed_todo(t: dict) -> dict:
    est = fmt_dur(t.get("est_s", 0))
    act = fmt_dur(t.get("actual_s", 0))
    title = t.get("label") or t.get("title") or t["id"]
    outcome = _normalise_outcome(t.get("outcome"))
    impl = t.get("implementation", {})
    ver = t.get("verification", {})
    if ver.get("status") == "blocked" and impl.get("status") == "completed":
        label = f"[BLOCKED:verification] {title} | implementation done; verification blocked | (done {act} / est {est})"
    elif impl.get("status") == "blocked":
        label = f"[BLOCKED:implementation] {title} | implementation blocked | (done {act} / est {est})"
    else:
        label = f"[{outcome}] {title} | (done {act} / est {est})"
    return {
        "id": t["id"], "content": label, "status": "completed", "active_form": label,
        "implementation_status": impl.get("status"), "verification_status": ver.get("status"),
        "waiver_status": t.get("waiver", {}).get("status"), "resolution_status": t.get("resolution", {}).get("status"),
    }


def _active_todo(t: dict) -> dict:
    est = fmt_dur(t.get("est_s", 0))
    title = t.get("label") or t.get("title") or t["id"]
    active_t = t.get("active_title") or title
    label = f"[active ~{est}] {title} | ID: {t['id']}"
    return {
        "id": t["id"], "content": label, "status": "in_progress", "active_form": f"[active ~{est}] {active_t} | ID: {t['id']}",
        "implementation_status": t.get("implementation", {}).get("status"), "verification_status": t.get("verification", {}).get("status"),
    }


def _pending_todo(t: dict) -> dict:
    est = fmt_dur(t.get("est_s", 0))
    title = t.get("label") or t.get("title") or t["id"]
    active_t = t.get("active_title") or title
    label = f"[milestone ~{est}] {title} | ID: {t['id']}"
    return {
        "id": t["id"], "content": label, "status": "pending", "active_form": f"[milestone ~{est}] {active_t} | ID: {t['id']}",
        "implementation_status": t.get("implementation", {}).get("status"), "verification_status": t.get("verification", {}).get("status"),
    }


def build_todos(state: dict, closed: bool = False) -> dict:
    tasks = state.get("tasks", [])
    total_est, rem_est = critical_path_times(state)
    items: list[dict] = []
    completed = [t for t in tasks if _task_status(t) == "completed"]
    active = [t for t in tasks if _task_status(t) == "in_progress"]
    pending = [t for t in tasks if _task_status(t) == "pending"]
    recent_completed = completed[-COMPLETED_TODO_LIMIT:]
    for t in recent_completed:
        items.append(_completed_todo(t))
    if len(completed) > len(recent_completed):
        older = completed[:-len(recent_completed)]
        older_done = sum(float(t.get("actual_s", 0) or 0) for t in older)
        older_est = sum(float(t.get("est_s", 0) or 0) for t in older)
        timing = f"(done {fmt_dur(older_done)} / est {fmt_dur(older_est)})"
        items.append({
            "id": "completed-summary",
            "content": f"Completed summary: {len(completed)} node(s); IDs: {', '.join(t['id'] for t in older)} | {timing}",
            "status": "completed", "active_form": f"Completed {len(completed)} node(s) | {timing}", "task_ids": [t["id"] for t in older],
        })
    active_slots = max(0, TODO_ITEM_LIMIT - len(items) - 1)
    for t in active[:active_slots]:
        items.append(_active_todo(t))
    remaining_slots = max(0, TODO_ITEM_LIMIT - len(items) - 1)
    for t in pending[:remaining_slots]:
        items.append(_pending_todo(t))
    if has_valid_closeout(state):
        act_total = fmt_dur(max(1, active_session_duration(state)))
        fin = f"[OK] Completion (done {act_total} / est {fmt_dur(total_est)})"
        items.append({"id": "Completion", "content": fin, "status": "completed", "active_form": fin})
    else:
        fin = f"Completion [Est: {fmt_dur(total_est)} | Rem: {fmt_dur(rem_est)} | Closeout receipt required]"
        items.append({"id": "Completion", "content": fin, "status": "pending", "active_form": fin})
    payload = {"todos": items}
    digest = canonical_hash(payload)
    return {
        "todos": items,
        "payload_hash": digest,
        "todo_payload_hash": digest,
        "session_id": state.get("session_id") or state.get("sid"),
        "state_version": state.get("state_version", STATE_VERSION),
        "closeout_required": not has_valid_closeout(state),
    }


def render_dispatch_prompt(run_dir: str, state: dict, node: dict) -> dict:
    by_id = {t["id"]: t for t in state.get("tasks", [])}
    nid = node["id"]
    persona = node.get("persona") or "wow-exec-stage-executor.md"
    role = short_role(persona)
    is_scrum = persona == "wow-exec-scrum-master.md"
    write_pkt = node.get("write_packet") or (f"{run_dir}/sync/{nid}-scrum.md" if is_scrum else f"{run_dir}/handoffs/{nid}-{role}.md")
    read_pkts: list[str] = []
    missing_packets: list[str] = []
    for d in node.get("deps", []):
        up = by_id.get(d)
        if up and up.get("write_packet"):
            if not Path(up["write_packet"]).is_file():
                missing_packets.append(f"{d}: {up['write_packet']}")
            read_pkts.append(up["write_packet"])
    if is_scrum:
        read_pkts.insert(0, f"{run_dir}/ledger.md")
    read_str = ", ".join(read_pkts) if read_pkts else "NONE"
    ws = node.get("write_scope", [])
    if is_scrum:
        allowed = f"{run_dir}/ only (NEVER edit tracked project files)"
    elif ws:
        allowed = ", ".join(ws) + f" (plus {run_dir}/ packet/raw log)"
    else:
        allowed = f"READ_ONLY on project files (write ONLY under {run_dir}/)"
    forbidden = node.get("forbidden_scope") or "All unlisted project files, unrequested rewrites/formatters; preserve existing uncommitted work"
    done_chk = node.get("done_check") or "Verify every claim deterministically and separate verified from inspected"
    goal = node.get("goal") or node["title"]
    cap_lines = 60 if is_scrum else 80
    label = node.get("label") or node["title"]
    prompt = (
        f"1. Call `view` on `{CONTAINER_SKILL_DIR}/personas/{persona}` and obey its boundaries, circuit breaker, and receipt rules.\n"
        f"2. Execute ONLY this Node Brief:\n"
        f"NODE_ID: {nid} | LABEL: {label} | PERSONA: {role} | RUN_BUS: {run_dir}\n"
        f"GOAL: {goal}\nREAD_PACKETS: {read_str}\n"
        f"WRITE_PACKET: {write_pkt} (<={cap_lines} lines; redirect stdout >20L to {run_dir}/raw/{nid}-{role}.log)\n"
        f"ALLOWED_SCOPE: {allowed}\nFORBIDDEN_SCOPE: {forbidden}\nDONE_CHECK: {done_chk}\n"
        f"BUDGET: max_turns={node.get('est_turns', 8)} | max_same_error_retries=2 -> on limit STOP immediately, log blocker in packet, return BLOCKED."
    )
    result = {"node_id": nid, "label": label, "persona": persona, "write_packet": write_pkt, "prompt": prompt}
    if node.get("resume_id"):
        result["resume_id"] = node["resume_id"]
    if missing_packets:
        result["validation_error"] = f"Missing upstream packet(s): {missing_packets}"
    return result


def validate_persona(persona: str, skill_root: Path | None = None) -> str | None:
    if not persona or Path(persona).name != persona or "/" in persona or "\\" in persona:
        return f"Invalid persona filename: {persona}"
    root = skill_root or Path(CONTAINER_SKILL_DIR)
    if not (root / "personas" / persona).is_file() and not (SKILL_DIR / "personas" / persona).is_file():
        return f"Persona is not available: {persona}"
    return None


def validate_required_tools(required_tools: list[str]) -> str | None:
    import os
    import shutil
    missing = []
    for tool in required_tools:
        if tool == "helm":
            helm_path = Path("/usr/local/bin/helm")
            if not helm_path.exists() and not shutil.which(tool):
                missing.append(tool)
        elif tool == "venv":
            if not os.access(".venv/bin/python", os.X_OK):
                missing.append(tool)
        elif tool == "ruff":
            if not shutil.which(tool):
                missing.append(tool)
        elif not shutil.which(tool):
            missing.append(tool)
    return f"Required tool(s) unavailable: {missing}" if missing else None


def validate_packet_path(run_dir: str, packet: str) -> str | None:
    root = Path(run_dir).resolve()
    candidate = Path(packet).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return f"Packet path escapes run_dir: {packet}"
    if not candidate.parent.is_dir():
        return f"Packet directory is unavailable: {candidate.parent}"
    return None


def inspect_packet_on_disk(pkt_path: str | None, is_scrum: bool) -> tuple[bool, int, list[str]]:
    if not pkt_path or not Path(pkt_path).is_file():
        return False, 0, []
    lines = Path(pkt_path).read_text(encoding="utf-8").splitlines()
    cap = 60 if is_scrum else 80
    feedbacks = []
    for ln in lines:
        if ln.strip().upper().startswith("SKILL_FEEDBACK:"):
            val = ln.split(":", 1)[1].strip()
            if val and val.lower() not in ("none", "n/a", "-"):
                feedbacks.append(val)
    return len(lines) <= cap, len(lines), feedbacks


def active_session_duration(state: dict, now: float | None = None) -> int:
    now = time.time() if now is None else now
    wall = max(0, now - float(state.get("t_start", now)))
    excluded = max(0, int(state.get("idle_s", 0)) + int(state.get("suspended_s", 0)))
    return max(1, int(round(wall - excluded)))


def compute_metrics(state: dict) -> dict:
    tasks = state.get("tasks", [])
    done = [t for t in tasks if _task_status(t) == "completed"]
    n = len(done)
    w0s = int(state.get("w0s", 1))
    common = {
        "active_duration_s": active_session_duration(state),
        "wall_duration_s": max(1, int(round(time.time() - float(state.get("t_start", time.time()))))),
        "idle_s": int(state.get("idle_s", 0)),
        "suspended_s": int(state.get("suspended_s", 0)),
    }
    if n == 0:
        return {"FTR": 1.0, "FPR": 0, "SCR": 0, "ECE": 1.0, "CDO": 0.0, "CHS": "100%", "W0S": w0s, "MSS": "100%", "FFV": 0, "completed": 0, "total": len(tasks), **common}
    ftr = round(sum(1 for t in done if _normalise_outcome(t.get("outcome")) == "OK") / n, 2)
    fpr = sum(1 for t in done if _fpr_evidence(t))
    scr = sum(int(t.get("scr_conflicts", 0)) for t in done)
    est_sum = sum(int(t.get("est_s", 0)) for t in done if int(t.get("est_s", 0)) > 0)
    act_sum = sum(int(t.get("actual_s", 0)) for t in done if int(t.get("est_s", 0)) > 0)
    ece = round(act_sum / est_sum, 2) if est_sum > 0 else 1.0
    cdo = round(sum(1 for t in done if t.get("is_meta")) / n, 2)
    chs_pct = int(round(100 * sum(1 for t in done if t.get("chs_ok", True)) / n))
    micro_ok = sum(1 for t in done if int(t.get("actual_s", 0)) <= 180 and int(t.get("turns_used") or t.get("est_turns", 6)) <= 12)
    mss_pct = int(round(100 * micro_ok / n))
    failed_times = sorted(int(t.get("actual_s", 0)) for t in done if _normalise_outcome(t.get("outcome")) in ("PARTIAL", "BLOCKED"))
    ffv = failed_times[len(failed_times) // 2] if failed_times else 0
    return {"FTR": ftr, "FPR": fpr, "SCR": scr, "ECE": ece, "CDO": cdo, "CHS": f"{chs_pct}%", "W0S": w0s, "MSS": f"{mss_pct}%", "FFV": ffv, "completed": n, "total": len(tasks), **common}


def control_actions(state: dict, m: dict) -> list[str]:
    actions: list[str] = []
    if m["W0S"] == 0 and m["completed"] == 0:
        actions.append("START_SMALL_VIOLATION_TRIM_TO_WAVE0_RECON")
    if m["completed"] > 0 and m["FTR"] < 0.75:
        actions.append("SHRINK_REMAINING_SCOPES_2X")
    if m["completed"] > 0 and int(m["MSS"].rstrip("%")) < 80:
        actions.append("ENFORCE_MICRO_SCOPING_SPLIT_UNDER_180S")
    if m["FFV"] > 180:
        actions.append("SLOW_FAILURE_LEAK_TIGHTEN_TIMERS_AND_SCOPE")
    if m["FPR"] > 0:
        actions.append("TRUST_DOWNGRADE_REQUIRE_VERIFIER_AND_CRITIC")
    if m["SCR"] >= 1:
        actions.append("PIN_SHARED_CONTRACT_VIA_SCRUM_MASTER")
    if m["ECE"] > 1.4:
        actions.append("SCALE_TIMERS_BY_ECE")
    cdo_cap = 0.45 if state.get("tier") == "T3" else 0.35
    if m["completed"] >= 3 and m["CDO"] > cdo_cap and m["FTR"] == 1.0:
        actions.append("REDUCE_COORDINATION_CEREMONY")
    if m["CHS"] != "100%":
        actions.append("PRUNE_OVERSIZED_PACKETS")
    return actions


def critical_path_times(state: dict) -> tuple[int, int]:
    tasks = state.get("tasks", [])
    by_id = {t["id"]: t for t in tasks}
    waves = state.get("waves") or [[t["id"]] for t in tasks]
    priors = state.get("priors") or {}
    tier_key = f"{state.get('tier', 'T2').lower()}_e2e_buffer"
    buf = float(priors.get(tier_key, 1.0))
    raw_total = sum(max((int(by_id[nid]["est_s"]) for nid in w if nid in by_id), default=0) for w in waves)
    raw_rem = sum(max((int(by_id[nid]["est_s"]) for nid in w if nid in by_id and _task_status(by_id[nid]) != "completed"), default=0) for w in waves)
    return int(round(raw_total * buf)), int(round(raw_rem * buf))


def write_ledger(run_dir: str, state: dict) -> None:
    m = compute_metrics(state)
    total_est, rem_est = critical_path_times(state)
    sigs = "; ".join(state.get("user_signals", [])) or "none"
    decs = "; ".join(state.get("decisions", [])) or "none"
    lines = [
        f"GOAL: {state['goal']} | TIER: {state['tier']} | SESSION_ID: {state['session_id']} | STATE_VERSION: {state['state_version']} | T_START: {int(state['t_start'])} | MAX_K: {state.get('max_parallel_k', MAX_K)}",
        f"E2E_FORECAST: est_wall_s={total_est} ({fmt_dur(total_est)}) | rem={fmt_dur(rem_est)} | waves={len(state.get('waves', []))} | risk={state.get('risk_hypothesis', 'none')}",
        f"ACTIVE_DURATION: active_s={m['active_duration_s']} wall_s={m['wall_duration_s']} idle_s={m['idle_s']} suspended_s={m['suspended_s']}",
        f"DECISIONS: {decs}", f"USER_SIGNALS: {sigs}", "TASKS:",
    ]
    for t in state.get("tasks", []):
        st = _task_status(t)
        extra = f"act={t.get('actual_s')}s wall={t.get('wall_s')}s outcome={t.get('outcome')} impl={t.get('implementation', {}).get('status')} ver={t.get('verification', {}).get('status')} waiver={t.get('waiver', {}).get('status')} resolution={t.get('resolution', {}).get('status')}" if st == "completed" else st
        deps = ",".join(t.get("deps", [])) or "-"
        lines.append(f"- {t['id']}: {t.get('label', t['title'])} (deps={deps}, est={t['est_s']}s, {extra})")
    lines.append(f"TELEMETRY: FTR={m['FTR']} | FPR={m['FPR']} | SCR={m['SCR']} | ECE={m['ECE']} | CDO={m['CDO']} | CHS={m['CHS']} | W0S={m['W0S']} | MSS={m['MSS']} | FFV={m['FFV']}s | done={m['completed']}/{m['total']}")
    lines.append(f"RESUMES: {len(state.get('resume_registrations', {}))} | RETRY_SEQ: {state.get('retry_seq', 0)}")
    atomic_write_text(Path(run_dir) / "ledger.md", "\n".join(lines) + "\n")


def load_state(run_dir: str) -> dict:
    return normalize_state(json.loads((Path(run_dir) / "state.json").read_text(encoding="utf-8")))


def save_state(run_dir: str, state: dict) -> None:
    state = normalize_state(state)
    payload = build_todos(state, closed=has_valid_closeout(state))
    state["todo_payload_hash"] = payload["payload_hash"]
    atomic_write_text(Path(run_dir) / "state.json", json.dumps(state, indent=2, ensure_ascii=False) + "\n")
    write_ledger(run_dir, state)


@contextmanager
def state_lock(run_dir: str):
    path = Path(run_dir)
    path.mkdir(parents=True, exist_ok=True)
    lock_path = path / ".state.lock"
    with open(lock_path, "a+", encoding="utf-8") as fh:
        if fcntl is not None:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            if fcntl is not None:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def build_retro_data(state: dict, hist_path: Path, now: float | None = None) -> dict:
    now = time.time() if now is None else now
    t_start = int(state["t_start"])
    wall_s = max(1, int(round(now - t_start)))
    act_s = active_session_duration(state, now)
    est_s, _ = critical_path_times(state)
    est_s = max(1, est_s)
    e2e_ratio = round(act_s / est_s, 2)
    m = compute_metrics(state)
    tasks = state.get("tasks", [])
    priors = state.get("priors") or parse_baselines(DEFAULT_BASELINES)
    cf_waves, _ = schedule_waves(tasks, MAX_K, MAX_K, uncapped=True) if tasks else ([], None)
    exec_waves = state.get("waves", [])
    wave_drift = len(exec_waves) - len(cf_waves)
    history = []
    if hist_path.is_file():
        for ln in hist_path.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                try:
                    history.append(json.loads(ln))
                except json.JSONDecodeError:
                    pass
    my_host = socket.gethostname()
    overlap = any(h.get("container") and h.get("container") != my_host and int(h.get("ts_start", 0)) < now and int(h.get("ts_end", 0)) > t_start for h in history[-20:])
    regression_warning = None
    recent_muts = [h for h in history[-10:] if h.get("skill_mutation") and h.get("skill_mutation") != "none"]
    if len(recent_muts) >= 1:
        last_mut = recent_muts[-1]["skill_mutation"]
        after = history[history.index(recent_muts[-1]):]
        bad = [h for h in after if float(h.get("ftr", 1.0)) < 0.75 or float(h.get("e2e_ratio", 1.0)) > 1.6]
        if len(bad) >= 2:
            regression_warning = f"ROLLBACK_CANDIDATE: '{last_mut}' preceded {len(bad)} degraded runs"
    candidate_updates: dict[str, float] = {}
    if len(history) >= 1 and not overlap:
        healthy_turns = [(int(t["actual_s"]) / max(1, int(t["turns_used"]))) for t in tasks if _task_status(t) == "completed" and _normalise_outcome(t.get("outcome")) == "OK" and t.get("turns_used")]
        if healthy_turns:
            obs_spt = sorted(healthy_turns)[len(healthy_turns) // 2]
            old_spt = float(priors.get("sec_per_turn_baseline", 14.0))
            candidate_updates["sec_per_turn_baseline"] = round(0.7 * old_spt + 0.3 * obs_spt, 2)
        tier_key = f"{state.get('tier', 'T2').lower()}_e2e_buffer"
        old_buf = float(priors.get(tier_key, 1.30))
        obs_buf = max(0.8, min(2.5, old_buf * e2e_ratio))
        candidate_updates[tier_key] = round(0.7 * old_buf + 0.3 * obs_buf, 2)
    positive_outliers = [t["id"] for t in tasks if _task_status(t) == "completed" and _normalise_outcome(t.get("outcome")) == "OK" and int(t.get("est_s", 0)) > 0 and (int(t.get("actual_s", 0)) / int(t["est_s"])) < 0.5]
    feedback = state.get("skill_feedback", [])
    user_sigs = state.get("user_signals", [])
    closeout_req = state.get("tier") in ("T2", "T3") or not (0.75 <= e2e_ratio <= 1.35) or m["FTR"] < 1.0 or m["FPR"] > 0 or m["SCR"] > 0 or m["W0S"] == 0 or int(m["MSS"].rstrip("%")) < 80 or m["FFV"] > 120 or bool(user_sigs) or bool(feedback)
    return {
        "t_start": t_start, "t_end": int(now), "est_s": est_s, "act_s": act_s, "wall_s": wall_s,
        "idle_s": int(state.get("idle_s", 0)), "suspended_s": int(state.get("suspended_s", 0)), "e2e_ratio": e2e_ratio,
        "metrics": m, "executed_waves": exec_waves, "counterfactual_min_waves": cf_waves, "extra_waves_over_min": wave_drift,
        "container_overlap_detected": overlap, "regression_warning": regression_warning, "damped_baseline_candidates": candidate_updates,
        "positive_outlier_nodes": positive_outliers, "skill_feedback": feedback, "user_signals": user_sigs, "closeout_required": closeout_req,
    }


def _session_error(state: dict, args: dict) -> dict | None:
    supplied = args.get("session_id") or args.get("sid")
    aliases = {str(state.get(key, "")) for key in ("session_id", "sid", "crush_session_id")}
    aliases.discard("")
    if supplied and supplied not in aliases:
        return {"error": f"Session mismatch: expected {state.get('session_id')}, got {supplied}"}
    sid8 = args.get("sid8")
    if sid8 and not any(alias.startswith(str(sid8)) for alias in aliases):
        return {"error": f"Session prefix mismatch: expected {state.get('session_id')}, got {sid8}"}
    return None


def _validate_new_node(n: dict, run_dir: str, state: dict) -> str | None:
    if not n.get("id") or not n.get("title"):
        return "Each node requires id and title"
    if not isinstance(n.get("deps", []), list) or not isinstance(n.get("write_scope", []), list):
        return f"Node {n.get('id')} deps/write_scope must be arrays"
    persona_error = validate_persona(n.get("persona") or "wow-exec-stage-executor.md")
    if persona_error:
        return f"{n['id']}: {persona_error}"
    tools_error = validate_required_tools(list(n.get("required_tools", [])))
    if tools_error:
        return f"{n['id']}: {tools_error}"
    packet = n.get("write_packet")
    if packet:
        packet_error = validate_packet_path(run_dir, packet)
        if packet_error:
            return f"{n['id']}: {packet_error}"
    return None


def _merge_plan(state: dict, run_dir: str, incoming: list[dict], max_k: int, priors: dict) -> tuple[list[dict], list[str], list[str], str | None]:
    existing_list = state.get("tasks", [])
    existing = {t["id"]: t for t in existing_list}
    incoming_ids = [n["id"] for n in incoming]
    if len(set(incoming_ids)) != len(incoming_ids):
        return [], [], [], "Duplicate node ID in incoming plan"
    for n in incoming:
        error = _validate_new_node(n, run_dir, state)
        if error:
            return [], [], [], error
    spt = float(priors.get("sec_per_turn_baseline", 14.0))
    merged: list[dict] = []
    oversize: list[str] = []
    preserved_completed: list[str] = []
    incoming_by_id = {n["id"]: n for n in incoming}
    for old in existing_list:
        nid = old["id"]
        if nid not in incoming_by_id:
            merged.append(old)
            continue
        n = incoming_by_id[nid]
        if _task_status(old) == "completed":
            merged.append(old)
            preserved_completed.append(nid)
            continue
        merged_task = _new_task(n, run_dir, old)
        if "est_turns" in n and n["est_turns"] is not None:
            est_turns = int(n["est_turns"])
        elif any(k in n for k in ("reads", "edits", "checks")):
            est_turns = int(n.get("reads", 2)) + int(n.get("edits", 0)) + int(n.get("checks", 0)) + 3
        else:
            est_turns = 6
        if "est_s" in n and n["est_s"] is not None:
            est_s = int(n["est_s"])
        else:
            chk_s = int(n.get("checks", 0)) * (25 if n.get("heavy", False) else 10)
            est_s = int(round(est_turns * spt + chk_s))
        merged_task["est_s"] = est_s
        merged_task["est_turns"] = est_turns
        if est_s > 180 or est_turns > 12:
            oversize.append(f"{nid}: SPLIT_REQUIRED — brutally narrow to 1 file/question <=12 turns / <=180s (got est_s={est_s}, est_turns={est_turns})")
        merged.append(merged_task)
    for n in incoming:
        if n["id"] in existing:
            continue
        task = _new_task(n, run_dir)
        if "est_turns" in n and n["est_turns"] is not None:
            est_turns = int(n["est_turns"])
        elif any(k in n for k in ("reads", "edits", "checks")):
            est_turns = int(n.get("reads", 2)) + int(n.get("edits", 0)) + int(n.get("checks", 0)) + 3
        else:
            est_turns = 6
        if "est_s" in n and n["est_s"] is not None:
            est_s = int(n["est_s"])
        else:
            chk_s = int(n.get("checks", 0)) * (25 if n.get("heavy", False) else 10)
            est_s = int(round(est_turns * spt + chk_s))
        task["est_s"] = est_s
        task["est_turns"] = est_turns
        if est_s > 180 or est_turns > 12:
            oversize.append(f"{n['id']}: SPLIT_REQUIRED — brutally narrow to 1 file/question <=12 turns / <=180s (got est_s={est_s}, est_turns={est_turns})")
        merged.append(task)
    return merged, oversize, preserved_completed, None


def _resume_registration(state: dict, resume_id: str) -> dict | None:
    registrations = state.get("resume_registrations", {})
    if isinstance(registrations, dict):
        return registrations.get(resume_id)
    if isinstance(registrations, list):
        return next((r for r in registrations if r.get("resume_id") == resume_id or r.get("node_id") == resume_id), None)
    return None


def _handle_call(name: str, args: dict) -> dict:
    if name == "wow_init":
        raw_sid = re.sub(r"[^a-zA-Z0-9_-]", "", str(args.get("session_id") or args.get("sid8") or os.environ.get("CRUSH_SESSION_ID") or ""))
        if not raw_sid:
            raw_sid = f"sid-{int(time.time())}-{os.getpid()}"
        sid8 = raw_sid[:8]
        requested_k = args.get("max_parallel_k")
        if requested_k is not None:
            k, error = checked_max_k(requested_k)
            if error or k is None:
                return {"error": error or "invalid MAX_K"}
        priors = parse_baselines(DEFAULT_BASELINES)
        max_k = min(MAX_K, int(requested_k or priors["max_parallel_k_readonly"]))
        run_dir = f"/tmp/wow-{raw_sid}-{slugify(args['goal'])}"
        with state_lock(run_dir):
            if (Path(run_dir) / "state.json").exists():
                return {"error": f"Session {raw_sid} is already initialized at {run_dir}; refusing to overwrite immutable state"}
            for sub in ("handoffs", "sync", "raw"):
                (Path(run_dir) / sub).mkdir(parents=True, exist_ok=True)
            state = {
                "state_version": STATE_VERSION, "session_id": raw_sid, "sid": raw_sid, "sid8": sid8,
                "crush_session_id": os.environ.get("CRUSH_SESSION_ID", ""),
                "goal": args["goal"], "tier": args["tier"], "risk_hypothesis": args.get("risk_hypothesis") or "none",
                "max_parallel_k": max_k, "priors": priors, "t_start": int(time.time()), "tasks": [], "waves": [],
                "active_wave_ids": [], "awaiting_reports": [], "wave_seq": 0, "retry_seq": 0,
                "resume_registrations": {}, "closeout_receipt": None, "todo_payload_hash": None,
                "history": [], "history_seq": 0, "idle_s": 0, "suspended_s": 0,
                "user_signals": [], "decisions": [], "skill_feedback": [],
            }
            append_history(state, "session_initialized", goal=args["goal"], tier=args["tier"])
            save_state(run_dir, state)
            return {"run_dir": run_dir, "sid8": sid8, "session_id": raw_sid, "sid": raw_sid, "state_version": STATE_VERSION, "t_start": state["t_start"], "priors": priors, "ledger": f"{run_dir}/ledger.md", "todos_payload": build_todos(state)}

    run_dir = args.get("run_dir")
    if not run_dir:
        return {"error": "run_dir is required"}
    with state_lock(run_dir):
        state = load_state(run_dir)
        session_error = _session_error(state, args)
        if session_error:
            return session_error
        priors = state.get("priors") or parse_baselines(DEFAULT_BASELINES)

        if name == "wow_plan_dag":
            raw_k = args.get("max_parallel_k")
            if raw_k is not None:
                k, error = checked_max_k(raw_k)
                if error or k is None:
                    return {"error": error or "invalid MAX_K"}
                max_k = int(k)
            else:
                max_k = min(MAX_K, int(state.get("max_parallel_k") or priors["max_parallel_k_readonly"]))
            merged, oversize, preserved_completed, error = _merge_plan(state, run_dir, args["nodes"], max_k, priors)
            if error:
                return {"error": error}
            waves, schedule_error = schedule_waves(merged, max_k, int(priors.get("max_parallel_k_heavy", 2)))
            if schedule_error:
                return {"error": schedule_error}
            start_small_warning = None
            if "w0s" not in state:
                by_id_m = {t["id"]: t for t in merged}
                w0 = [by_id_m[i] for i in waves[0]] if waves else []
                w0_ok = len(merged) <= 3 and all(not t.get("write_scope") and t["est_s"] <= 105 and t["est_turns"] <= 6 for t in w0)
                state["w0s"] = 1 if w0_ok else 0
                if not w0_ok:
                    start_small_warning = "UPFRONT_OVERPLANNING (W0S=0): Start with Wave 0 read-only micro-analysis (<=3 initial nodes, <=90s, <=6 turns) before planning execution waves."
            state["max_parallel_k"] = max_k
            state["tasks"] = merged
            state["waves"] = waves
            append_history(state, "dag_planned", node_ids=[n["id"] for n in args["nodes"]], waves=waves, preserved_completed=preserved_completed)
            save_state(run_dir, state)
            total_est, rem_est = critical_path_times(state)
            return {"waves": waves, "critical_path_est_s": total_est, "remaining_est_s": rem_est, "w0s": state["w0s"], "start_small_warning": start_small_warning, "oversize_warnings": oversize, "preserved_completed": preserved_completed, "state_version": state["state_version"], "session_id": state["session_id"], "todo_payload_hash": state["todo_payload_hash"], "todos_payload": build_todos(state)}

        if name == "wow_next_wave":
            tasks = state.get("tasks", [])
            m = compute_metrics(state)
            by_id = {t["id"]: t for t in tasks}
            pending = [t for t in tasks if _task_status(t) == "pending"]
            ready_candidates = [t for t in pending if _dependency_satisfied(t, by_id)]
            max_k_ro = min(MAX_K, max(1, int(state.get("max_parallel_k", priors["max_parallel_k_readonly"]))))
            max_k_hv = min(MAX_K_HEAVY, max(1, int(priors.get("max_parallel_k_heavy", 2))))
            wave_nodes: list[dict] = []
            for t in ready_candidates:
                cap = _wave_cap(t, wave_nodes, max_k_ro, max_k_hv)
                if len(wave_nodes) >= cap:
                    continue
                if any(scopes_overlap(t.get("write_scope", []), w.get("write_scope", [])) for w in wave_nodes):
                    continue
                wave_nodes.append(t)
            partials = [t["id"] for t in tasks if _task_status(t) == "completed" and _normalise_outcome(t.get("outcome")) == "PARTIAL"]
            blocked = [t["id"] for t in tasks if _task_status(t) == "completed" and _normalise_outcome(t.get("outcome")) == "BLOCKED"]
            active = list(state.get("active_wave_ids", []))
            all_done = bool(tasks) and all(_task_status(t) == "completed" for t in tasks) and not active
            unresolved = [t["id"] for t in tasks if _task_status(t) == "completed" and t.get("resolution", {}).get("status") != "resolved" and t.get("waiver", {}).get("status") != "approved"]
            last_wave = state.get("last_completed_wave_ids", [])
            last_had_multi_non_scrum = len(last_wave) >= 2 and not any(by_id.get(i, {}).get("persona") == "wow-exec-scrum-master.md" for i in last_wave) and not any(t.get("persona") == "wow-exec-scrum-master.md" for t in wave_nodes)
            return {"ready_node_ids": [t["id"] for t in wave_nodes], "recommended_timer_s": wave_timer_s(wave_nodes, priors, m["ECE"]) if wave_nodes else 0, "needs_scrum_sync": last_had_multi_non_scrum or m["SCR"] >= 1, "partial_nodes": partials, "blocked_nodes": blocked, "all_done": all_done, "closeout_blockers": unresolved, "active_wave_ids": active, "awaiting_reports": list(state.get("awaiting_reports", [])), "metrics": m, "control_actions": control_actions(state, m)}

        if name == "wow_resume_node":
            source_id = args["task_id"]
            by_id = {t["id"]: t for t in state.get("tasks", [])}
            source = by_id.get(source_id)
            if source is None:
                return {"error": f"Unknown source task_id: {source_id}"}
            requested_resume = args.get("resume_id")
            if requested_resume and not _resume_registration(state, requested_resume):
                return {"error": f"Untracked resume ID: {requested_resume}"}
            if requested_resume:
                registration = _resume_registration(state, requested_resume)
                return {"ok": True, "resume_id": requested_resume, "registration": registration, "todos_payload": build_todos(state)}
            if args.get("resume_key"):
                registrations = state.get("resume_registrations", {})
                if isinstance(registrations, dict):
                    for registration in registrations.values():
                        if registration.get("resume_key") == args["resume_key"]:
                            return {"ok": True, "resume_id": registration["resume_id"], "registration": registration, "todos_payload": build_todos(state)}
            seq = int(state.get("retry_seq", 0)) + 1
            state["retry_seq"] = seq
            resume_id = f"{source_id}-r{seq:02d}"
            while resume_id in by_id or _resume_registration(state, resume_id):
                seq += 1
                state["retry_seq"] = seq
                resume_id = f"{source_id}-r{seq:02d}"
            label = args.get("label") or f"Retry {seq}: {source.get('label', source['title'])}"
            persona = args.get("persona") or "wow-fix-blocker-solver.md"
            node = {
                "id": resume_id, "title": label, "label": label, "active_title": f"Retrying {source.get('label', source['title'])}",
                "persona": persona, "goal": args.get("goal") or f"Resolve the blocker from {source_id}",
                "deps": list(args.get("deps", [source_id])), "write_scope": list(args.get("write_scope", source.get("write_scope", []))),
                "forbidden_scope": args.get("forbidden_scope") or source.get("forbidden_scope"), "done_check": args.get("done_check") or source.get("done_check"),
                "heavy": bool(args.get("heavy", False)), "required_tools": list(args.get("required_tools", [])),
                "retry_of": source_id, "resume_id": resume_id,
            }
            if "est_s" in args:
                node["est_s"] = int(args["est_s"])
            if "est_turns" in args:
                node["est_turns"] = int(args["est_turns"])
            error = _validate_new_node(node, run_dir, state)
            if error:
                return {"error": error}
            task = _new_task(node, run_dir)
            if "est_s" in args:
                task["est_s"] = int(args["est_s"])
            if "est_turns" in args:
                task["est_turns"] = int(args["est_turns"])
            state["tasks"].append(task)
            registration = {
                "resume_id": resume_id, "node_id": resume_id, "retry_seq": seq, "session_id": state["session_id"], "sid": state["sid"],
                "source_task_id": source_id, "label": label, "resume_key": args.get("resume_key"), "registered_at": int(time.time()),
                "status": "registered", "state_version": state["state_version"],
            }
            registrations = state.setdefault("resume_registrations", {})
            if not isinstance(registrations, dict):
                registrations = {}
                state["resume_registrations"] = registrations
            registrations[resume_id] = registration
            source_resolution = source.setdefault("resolution", {})
            source_resolution.setdefault("resume_ids", []).append(resume_id)
            if source_resolution.get("status") == "resolved":
                source_resolution["status"] = "open"
                source_resolution.setdefault("open_gaps", []).append(f"Recovery resume registered: {resume_id}")
            waves, schedule_error = schedule_waves(state["tasks"], min(MAX_K, int(state.get("max_parallel_k", 1))), min(MAX_K, int(priors.get("max_parallel_k_heavy", 2))))
            if schedule_error:
                return {"error": f"Resume could not be scheduled: {schedule_error}"}
            state["waves"] = waves
            timer_name = f"wow-retry-{seq:02d}"
            state["last_resume_timer_name"] = timer_name
            state["last_resume_timer_s"] = wave_timer_s([task], priors, compute_metrics(state)["ECE"])
            append_history(state, "resume_registered", resume_id=resume_id, source_task_id=source_id, label=label)
            dispatch = render_dispatch_prompt(run_dir, state, task)
            if dispatch.get("validation_error"):
                return {"error": dispatch["validation_error"]}
            save_state(run_dir, state)
            return {"ok": True, "resume_id": resume_id, "retry_id": resume_id, "retry_seq": seq, "resume_label": label, "label": label, "node_id": resume_id, "registration": registration, "agent_send": {"resume_id": resume_id, "label": label, "node_id": resume_id}, "dispatch": dispatch, "dispatches": [dispatch], "waves": waves, "timer_name": timer_name, "recommended_timer_s": state["last_resume_timer_s"], "timing": {"timer_name": timer_name, "recommended_timer_s": state["last_resume_timer_s"]}, "todos_payload": build_todos(state), "state_version": state["state_version"], "session_id": state["session_id"]}

        if name == "wow_wave_start":
            ids = list(args.get("node_ids") or ([args["task_id"]] if args.get("task_id") else []))
            resume_id = args.get("resume_id")
            if resume_id:
                registration = _resume_registration(state, resume_id)
                if not registration:
                    return {"error": f"Untracked resume ID: {resume_id}"}
                if resume_id not in ids:
                    ids.append(resume_id)
            if not ids:
                return {"error": "Provide node_ids or task_id"}
            if len(set(ids)) != len(ids):
                return {"error": "Duplicate node IDs in wave"}
            by_id = {t["id"]: t for t in state["tasks"]}
            missing = [i for i in ids if i not in by_id]
            if missing:
                return {"error": f"Unknown node id(s): {missing}"}
            for nid in ids:
                task = by_id[nid]
                if _task_status(task) == "completed":
                    return {"error": f"Completed task {nid} is append-only and cannot be restarted"}
                if task.get("resume_id") and not _resume_registration(state, task["resume_id"]):
                    return {"error": f"Untracked resume ID: {task['resume_id']}"}
                if not _dependency_satisfied(task, by_id):
                    return {"error": f"Dependencies are not verified/resolved for node {nid}"}
                persona_error = validate_persona(task.get("persona") or "wow-exec-stage-executor.md")
                if persona_error:
                    return {"error": f"{nid}: {persona_error}"}
                tools_error = validate_required_tools(list(task.get("required_tools", [])))
                if tools_error:
                    return {"error": f"{nid}: {tools_error}"}
                packet_error = validate_packet_path(run_dir, task.get("write_packet") or "")
                if packet_error:
                    return {"error": f"{nid}: {packet_error}"}
            if state.get("active_wave_ids"):
                return {"error": f"Wave already active: {state['active_wave_ids']}; finish it with wow_wave_done"}
            max_k = min(MAX_K, int(state.get("max_parallel_k", 1)))
            if len(ids) > max_k:
                return {"error": f"Wave has {len(ids)} workers; MAX_K={max_k}"}
            wave_nodes = [by_id[i] for i in ids]
            if any(_is_deep_or_heavy(t) for t in wave_nodes):
                heavy_cap = min(MAX_K_HEAVY, int(priors.get("max_parallel_k_heavy", 2)))
                if len(ids) > heavy_cap:
                    return {"error": f"Heavy/deep wave exceeds MAX_K={heavy_cap}"}
            elif not all(_is_light_scout_or_probe(t) for t in wave_nodes) and len(ids) > MAX_K_HEAVY:
                return {"error": f"Only very light scouts/probes may use MAX_K=3; wave cap is {MAX_K_HEAVY}"}
            dispatches = []
            for nid in ids:
                d = render_dispatch_prompt(run_dir, state, by_id[nid])
                if d.get("validation_error"):
                    return {"error": d["validation_error"]}
                dispatches.append(d)
            now = time.time()
            state["wave_seq"] = int(state.get("wave_seq", 0)) + 1
            timer_name = f"wow-w{state['wave_seq']}"
            state["active_timer_name"] = timer_name
            state["active_wave_ids"] = ids
            state["awaiting_reports"] = ids
            for nid in ids:
                t = by_id[nid]
                t["started_at"] = now
                t["active_started_at"] = now
                t["status"] = "in_progress"
                t["implementation"]["status"] = "in_progress"
                t["implementation"]["started_at"] = now
                t["verification"]["status"] = "pending"
                t["write_packet"] = dispatches[ids.index(nid)]["write_packet"]
            append_history(state, "wave_started", node_ids=ids, timer_name=timer_name)
            save_state(run_dir, state)
            m = compute_metrics(state)
            topic = ", ".join(by_id[i]["label"] for i in ids[:2])
            return {"started_ids": ids, "active_wave_ids": ids, "awaiting_reports": ids, "timer_name": timer_name, "recommended_timer_s": wave_timer_s([by_id[i] for i in ids], priors, m["ECE"]), "waiting_phrase": f"Waiting on {topic}.", "dispatches": dispatches, "todos_payload": build_todos(state), "state_version": state["state_version"], "session_id": state["session_id"]}

        if name == "wow_wave_done":
            tid = args["task_id"]
            found = next((t for t in state["tasks"] if t["id"] == tid), None)
            if found is None:
                return {"error": f"Unknown task_id: {tid}"}
            if _task_status(found) == "completed":
                return {"error": f"Completed task {tid} is append-only; register a resume instead"}
            if tid not in state.get("active_wave_ids", []) and not found.get("started_at"):
                return {"error": f"Task {tid} was not dispatched; start its tracked wave first"}
            now = time.time()
            started = found.get("active_started_at") or found.get("started_at") or now
            is_scrum = found.get("persona") == "wow-exec-scrum-master.md"
            pkt_ok, pkt_lines, fbs = inspect_packet_on_disk(found.get("write_packet"), is_scrum)
            raw_out = _normalise_outcome(args["outcome"])
            impl_out = _normalise_outcome(args.get("implementation_outcome") or raw_out)
            ver_out = _normalise_outcome(args.get("verification_outcome") or raw_out)
            impl_status = args.get("implementation_status") or ("completed" if impl_out in ("OK", "PARTIAL") else "blocked")
            ver_status = args.get("verification_status") or ("blocked" if ver_out == "BLOCKED" else "completed")
            upstream_claim = _normalise_outcome(args.get("upstream_claim") or raw_out)
            verifier_rejected = bool(args.get("verifier_rejected") or args.get("downstream_verifier_rejected"))
            fpr_escape = bool(verifier_rejected and upstream_claim in ("OK", "PASS"))
            overall = raw_out
            if args.get("verification_outcome") is not None and raw_out == "OK" and ver_out == "BLOCKED":
                overall = "BLOCKED"
            idle = int(args.get("idle_s", 0) or 0)
            suspended = int(args.get("suspended_s", 0) or 0)
            wall_s = max(0, int(round(now - float(started))))
            excluded = int(found.get("excluded_idle_s", 0)) + int(found.get("excluded_suspended_s", 0)) + idle + suspended
            active_s = max(1, int(round(wall_s - excluded)))
            found["status"] = "completed"
            found["outcome"] = overall
            found["upstream_claim"] = upstream_claim
            found["actual_s"] = active_s
            found["wall_s"] = wall_s
            found["excluded_idle_s"] = int(found.get("excluded_idle_s", 0)) + idle
            found["excluded_suspended_s"] = int(found.get("excluded_suspended_s", 0)) + suspended
            found["turns_used"] = args.get("turns_used")
            found["fpr_escape"] = fpr_escape
            found["fpr_escapes"] = 1 if fpr_escape else 0
            found["scr_conflicts"] = int(args.get("scr_conflicts", 0))
            found["implementation"] = {"status": impl_status, "outcome": impl_out, "started_at": found.get("implementation", {}).get("started_at") or started, "actual_s": active_s}
            found["verification"] = {"status": ver_status, "outcome": ver_out, "report": args.get("verification_report"), "rejected": verifier_rejected}
            waiver_status = args.get("waiver_status") or "none"
            found["waiver"] = {"status": waiver_status, "reason": args.get("waiver_reason"), "receipt": args.get("waiver_receipt")}
            resolution_status = args.get("resolution_status") or ("resolved" if overall == "OK" and ver_status == "completed" else "open")
            # Rejected OK/PASS claims always remain unresolved, even when the
            # caller supplies a legacy resolved status or a successful verifier outcome.
            if fpr_escape:
                resolution_status = "open"
            gaps = list(args.get("open_gaps", []))
            if resolution_status == "open" and not gaps:
                gaps = ["verification or implementation requires resolution"]
            found["resolution"] = {"status": resolution_status, "summary": args.get("resolution"), "resume_ids": list(args.get("resume_ids", found.get("resolution", {}).get("resume_ids", []))), "open_gaps": gaps}
            # A successful retry resolves the source's open gap while the
            # source's original implementation/verification history remains
            # immutable in the append-only event log.
            if found.get("retry_of"):
                source = next((t for t in state["tasks"] if t["id"] == found["retry_of"]), None)
                if source is not None:
                    source_resolution = source.setdefault("resolution", {})
                    source_resolution["status"] = "resolved" if resolution_status == "resolved" else "open"
                    source_resolution["summary"] = f"Resolved by retry {found['id']}" if resolution_status == "resolved" else None
                    source_resolution.setdefault("resume_ids", []).append(found["id"])
                    source_resolution["open_gaps"] = [] if resolution_status == "resolved" else ["retry did not resolve the source gap"]
                    append_history(state, "resolution_linked", source_task_id=source["id"], resume_id=found["id"], status=source_resolution["status"])
            found["packet_lines"] = pkt_lines
            found["chs_ok"] = pkt_ok
            for fb in fbs:
                entry = f"[{tid}] {fb}"
                if entry not in state.setdefault("skill_feedback", []):
                    state["skill_feedback"].append(entry)
            state["idle_s"] = int(state.get("idle_s", 0)) + idle
            state["suspended_s"] = int(state.get("suspended_s", 0)) + suspended
            append_history(state, "task_completed", task=deepcopy(found))
            active_wave = list(state.get("active_wave_ids", []))
            completed_timer_name = state.get("active_timer_name")
            still_running = [t for t in state["tasks"] if t["id"] in active_wave and _task_status(t) != "completed"]
            if still_running:
                still_running[0]["status"] = "in_progress"
                still_running[0]["implementation"]["status"] = "in_progress"
                state["awaiting_reports"] = [t["id"] for t in still_running]
            if not still_running and active_wave:
                state["last_completed_wave_ids"] = active_wave
                state["active_wave_ids"] = []
                state["awaiting_reports"] = []
                state["last_completed_timer_name"] = completed_timer_name
                state["active_timer_name"] = None
            save_state(run_dir, state)
            m = compute_metrics(state)
            wave_complete = len(still_running) == 0
            return {
                "task_id": tid, "actual_s": found["actual_s"], "wall_s": found["wall_s"], "active_duration_s": found["actual_s"],
                "idle_s": found["excluded_idle_s"], "suspended_s": found["excluded_suspended_s"], "packet_verified_on_disk": found["chs_ok"],
                "packet_lines": found.get("packet_lines", 0), "wave_complete": wave_complete, "waiting_on_ids": [t["id"] for t in still_running],
                "next_action": (f"CANCEL_TIMER ({completed_timer_name}) AND CALL wow_next_wave" if wave_complete and completed_timer_name else ("CALL wow_next_wave" if wave_complete else "KEEP_WAITING (output waiting_phrase and end turn)")),
                "cancel_timer_name": completed_timer_name if wave_complete else None,
                "implementation": found["implementation"], "verification": found["verification"], "waiver": found["waiver"], "resolution": found["resolution"],
                "fpr_escape": found["fpr_escape"], "metrics": m, "control_actions": control_actions(state, m), "todos_payload": build_todos(state),
                "state_version": state["state_version"], "session_id": state["session_id"],
            }

        if name == "wow_log_signal":
            if args.get("user_signal"):
                state.setdefault("user_signals", []).append(str(args["user_signal"]))
            if args.get("decision"):
                state.setdefault("decisions", []).append(str(args["decision"]))
            idle = int(args.get("idle_s", 0) or 0)
            suspended = int(args.get("suspended_s", 0) or 0)
            state["idle_s"] = int(state.get("idle_s", 0)) + idle
            state["suspended_s"] = int(state.get("suspended_s", 0)) + suspended
            append_history(state, "signal_logged", user_signal=args.get("user_signal"), decision=args.get("decision"), idle_s=idle, suspended_s=suspended)
            save_state(run_dir, state)
            return {"ok": True, "user_signals": state.get("user_signals", []), "decisions": state.get("decisions", []), "idle_s": state["idle_s"], "suspended_s": state["suspended_s"]}

        if name == "wow_retro_report":
            hist = Path(args.get("history_path") or DEFAULT_HISTORY)
            idle = int(args.get("idle_s", 0) or 0)
            suspended = int(args.get("suspended_s", 0) or 0)
            if idle or suspended:
                state["idle_s"] = int(state.get("idle_s", 0)) + idle
                state["suspended_s"] = int(state.get("suspended_s", 0)) + suspended
                append_history(state, "timing_gaps_recorded", idle_s=idle, suspended_s=suspended)
                save_state(run_dir, state)
            retro = build_retro_data(state, hist)
            retro["session_id"] = state["session_id"]
            retro["state_version"] = state["state_version"]
            return retro

        if name == "wow_closeout":
            skill_root = Path(args.get("skill_dir") or SKILL_DIR)
            hist = Path(args.get("history_path") or DEFAULT_HISTORY)
            idle = int(args.get("idle_s", 0) or 0)
            suspended = int(args.get("suspended_s", 0) or 0)
            if idle or suspended:
                state["idle_s"] = int(state.get("idle_s", 0)) + idle
                state["suspended_s"] = int(state.get("suspended_s", 0)) + suspended
            violations = verify_skill_line_caps(skill_root)
            if violations:
                return {"error": f"Hard line-cap violation(s) — compress before closeout: {violations}"}
            if state.get("active_wave_ids"):
                return {"error": f"Cannot close out while wave is active: {state['active_wave_ids']}"}
            tasks = state.get("tasks", [])
            if not tasks or any(_task_status(t) != "completed" for t in tasks):
                return {"error": "Cannot close out before every task has a terminal report"}
            unresolved = [t["id"] for t in tasks if t.get("resolution", {}).get("status") != "resolved" and t.get("waiver", {}).get("status") != "approved"]
            if unresolved:
                return {"error": f"Cannot close out with unresolved task(s): {unresolved}; register a resume or record an approved waiver"}
            retro = build_retro_data(state, hist)
            applied_baselines = []
            if args.get("apply_baseline_updates", True) and retro["damped_baseline_candidates"]:
                applied_baselines = update_baselines_file(skill_root / "calibration" / "wow-baselines.md", retro["damped_baseline_candidates"])
                recheck = verify_skill_line_caps(skill_root)
                if recheck:
                    return {"error": f"Line-cap violation after baseline update: {recheck}"}
            m = retro["metrics"]
            record = {
                "ts_start": retro["t_start"], "ts_end": retro["t_end"], "container": socket.gethostname(),
                "session_id": state["session_id"], "sid": state["sid"], "state_version": state["state_version"], "domain": args["domain"],
                "tier": state["tier"], "est_s": retro["est_s"], "act_s": retro["act_s"], "wall_s": retro["wall_s"],
                "idle_s": retro["idle_s"], "suspended_s": retro["suspended_s"], "e2e_ratio": retro["e2e_ratio"], "ftr": m["FTR"],
                "fpr": m["FPR"], "scr": m["SCR"], "cdo": m["CDO"], "w0s": m["W0S"], "mss": m["MSS"], "ffv_s": m["FFV"],
                "surprise": args["surprise"], "skill_mutation": args["skill_mutation"], "expected_effect": args["expected_effect"],
            }
            hist.parent.mkdir(parents=True, exist_ok=True)
            with open(hist, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            mut_desc = args["skill_mutation"]
            if applied_baselines:
                mut_desc += f" (baselines: {', '.join(applied_baselines)})"
            footer = f"E2E Forecast vs Active Actual: ~{fmt_dur(retro['est_s'])} vs ~{fmt_dur(retro['act_s'])} ({retro['e2e_ratio']}x); raw wall={fmt_dur(retro['wall_s'])}. Metrics: FTR={m['FTR']}, FPR={m['FPR']}, SCR={m['SCR']}, ECE={m['ECE']}, CDO={m['CDO']}, CHS={m['CHS']}, W0S={m['W0S']}, MSS={m['MSS']}, FFV={m['FFV']}s. Skill Evolution Persisted: {mut_desc}."
            receipt = {
                "receipt_id": f"closeout-{state['session_id']}-{int(state.get('history_seq', 0)) + 1}", "session_id": state["session_id"],
                "sid": state["sid"], "run_dir": run_dir, "state_version": state["state_version"], "issued_at": int(time.time()),
                "history_record": record, "todo_payload_hash": None,
            }
            state["closeout_receipt"] = receipt
            append_history(state, "closeout_recorded", receipt_id=receipt["receipt_id"], session_id=state["session_id"])
            save_state(run_dir, state)
            state["closeout_receipt"]["todo_payload_hash"] = state["todo_payload_hash"]
            save_state(run_dir, state)
            return {"ok": True, "record": record, "closeout_receipt": state["closeout_receipt"], "applied_baselines": applied_baselines, "footer": footer, "todos_payload": build_todos(state, closed=True), "state_version": state["state_version"], "session_id": state["session_id"]}

    return {"error": f"Unknown tool: {name}"}


def handle_call(name: str, args: dict) -> dict:
    return _handle_call(name, args)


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
        if req_id is None:
            continue
        if method == "initialize":
            send({"jsonrpc": "2.0", "id": req_id, "result": {"protocolVersion": params.get("protocolVersion", "2024-11-05"), "capabilities": {"tools": {}}, "serverInfo": {"name": "wow", "version": "3.0.0"}}})
        elif method == "ping":
            send({"jsonrpc": "2.0", "id": req_id, "result": {}})
        elif method == "tools/list":
            send({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            try:
                payload = handle_call(params.get("name", ""), params.get("arguments") or {})
            except Exception as exc:
                payload = {"error": str(exc)}
            send({"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps(payload)}], "isError": "error" in payload}})
        else:
            send({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}})


if __name__ == "__main__":
    main()
