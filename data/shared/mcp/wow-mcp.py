#!/usr/bin/env python3
"""Stdio MCP server owning 100% of deterministic way-of-work orchestration logic:
- Bus & session initialization (/tmp/wow-<sid8>-<goal>/)
- Structural node estimation from wow-baselines.md priors (turns, seconds, heavy K cap, E2E buffer)
- DAG validation (cycles, missing deps, oversize >15t/>240s split gate, disjoint write_scope prefix check)
- Topological parallel wave scheduling & async partial-wave tracking (KEEP_WAITING vs WAVE_COMPLETE)
- Canonical subagent dispatch prompt & /tmp packet path rendering (zero path/case typos)
- Wall-clock timing (zero subagent `date +%s` calls), disk packet CHS check & SKILL_FEEDBACK extraction
- Exact Crush `todos_payload` formatting (human durations, active_form prefix, Completion [Est | Rem])
- 6-metric computation, mid-run control_actions, counterfactual min-wave DAG replay, container overlap check,
  damped 0.7/0.3 baseline updates, 24-file hard line-cap enforcement, and wow-run-history.jsonl closeout.
"""
import json
import os
import re
import socket
import sys
import time
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent / "skills" / "way-of-work"
CONTAINER_SKILL_DIR = "/home/sandbox/.shared/skills/way-of-work"
DEFAULT_BASELINES = SKILL_DIR / "calibration" / "wow-baselines.md"
DEFAULT_HISTORY = SKILL_DIR / "calibration" / "wow-run-history.jsonl"

TOOLS = [
    {
        "name": "wow_init",
        "description": "Initialize /tmp/wow-<sid8>-<goal> bus, read wow-baselines.md priors, stamp t_start, and create state.json + ledger.md.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "sid8": {"type": "string", "description": "Session ID or 8-char prefix (auto-generated if empty)."},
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
        "description": "Size nodes from structural counts or explicit est_s, validate DAG & disjoint write_scope, schedule waves, compute buffered critical-path E2E, and return `todos_payload`.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_dir": {"type": "string"},
                "max_parallel_k": {"type": "integer"},
                "nodes": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                            "title": {"type": "string", "description": "Task-specific plain-English title."},
                            "active_title": {"type": "string", "description": "Present-participle title for active_form."},
                            "persona": {"type": "string", "description": "Filename in personas/, e.g. wow-plan-context-scout.md."},
                            "goal": {"type": "string", "description": "Single observable outcome for this subagent."},
                            "deps": {"type": "array", "items": {"type": "string"}, "default": []},
                            "write_scope": {"type": "array", "items": {"type": "string"}, "default": []},
                            "forbidden_scope": {"type": "string"},
                            "done_check": {"type": "string"},
                            "reads": {"type": "integer", "description": "Estimated files/packets to inspect."},
                            "edits": {"type": "integer", "description": "Estimated files/artifacts to modify."},
                            "checks": {"type": "integer", "description": "Estimated verification commands to run."},
                            "heavy": {"type": "boolean", "default": False, "description": "True if running builds, test suites, or high-RAM workloads."},
                            "est_s": {"type": "integer", "description": "Optional explicit seconds override (computed from reads/edits/checks if omitted)."},
                            "est_turns": {"type": "integer"},
                            "is_meta": {"type": "boolean"},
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
        "description": "Return next runnable wave (respecting deps, disjoint write scopes, heavy/readonly K caps), timer_s, scrum-sync need, PARTIAL/BLOCKED remainders, and metric control_actions.",
        "inputSchema": {
            "type": "object",
            "properties": {"run_dir": {"type": "string"}},
            "required": ["run_dir"],
        },
    },
    {
        "name": "wow_wave_start",
        "description": "Start a wave of node_ids: stamp Manager wall-clock start, return canonical `dispatches` (ready-to-send `agent_dispatch` prompts + packet paths), `timer_name`, `recommended_timer_s`, `waiting_phrase`, and `todos_payload`.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_dir": {"type": "string"},
                "node_ids": {"type": "array", "items": {"type": "string"}},
                "task_id": {"type": "string"},
            },
            "required": ["run_dir"],
        },
    },
    {
        "name": "wow_wave_done",
        "description": "Record completion of a subagent node: measure true wall-clock, verify packet on disk (line cap <=80/60 & extract SKILL_FEEDBACK), advance active todo if wave siblings still running, report KEEP_WAITING vs WAVE_COMPLETE, and return `todos_payload`.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_dir": {"type": "string"},
                "task_id": {"type": "string"},
                "outcome": {"type": "string", "enum": ["OK", "PASS", "PARTIAL", "BLOCKED"]},
                "fpr_escapes": {"type": "integer", "default": 0},
                "scr_conflicts": {"type": "integer", "default": 0},
                "turns_used": {"type": "integer"},
            },
            "required": ["run_dir", "task_id", "outcome"],
        },
    },
    {
        "name": "wow_log_signal",
        "description": "Record a mid-run user nudge/question (USER_SIGNALS) or key assumption/decision into state.json + ledger.md without manual file editing.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_dir": {"type": "string"},
                "user_signal": {"type": "string"},
                "decision": {"type": "string"},
            },
            "required": ["run_dir"],
        },
    },
    {
        "name": "wow_retro_report",
        "description": "Deterministically compute Phase 06 retro package: E2E ratios, counterfactual min-wave DAG vs executed waves, multi-container timestamp overlap, prior-mutation regression check, damped baseline candidates, SKILL_FEEDBACK & USER_SIGNALS rollup, and closeout_required flag.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_dir": {"type": "string"},
                "baselines_path": {"type": "string"},
                "history_path": {"type": "string"},
            },
            "required": ["run_dir"],
        },
    },
    {
        "name": "wow_closeout",
        "description": "Verify all 24 skill files obey hard line caps, optionally apply damped numeric updates to wow-baselines.md, append 1 validated JSON line to wow-run-history.jsonl, and return final `todos_payload` + 3-line `footer`.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_dir": {"type": "string"},
                "domain": {"type": "string"},
                "surprise": {"type": "string"},
                "skill_mutation": {"type": "string"},
                "expected_effect": {"type": "string"},
                "apply_baseline_updates": {"type": "boolean", "default": True},
                "skill_dir": {"type": "string"},
                "history_path": {"type": "string"},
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
        return priors
    txt = path.read_text(encoding="utf-8")
    for key in list(priors.keys()):
        m = re.search(rf"`{re.escape(key)}`:\s*`([0-9.]+)`", txt)
        if m:
            val = float(m.group(1))
            priors[key] = int(val) if key.startswith("max_parallel_") else val
    return priors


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
        tmp = path.with_suffix(".md.tmp")
        tmp.write_text(txt, encoding="utf-8")
        tmp.replace(path)
    return applied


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
    name = persona.removesuffix(".md")
    return name.removeprefix("wow-")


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
    for pa in na:
        for pb in nb:
            if pa == pb or pa.startswith(pb + "/") or pb.startswith(pa + "/"):
                return True
    return False


def schedule_waves(nodes: list[dict], max_k_ro: int, max_k_heavy: int, uncapped: bool = False) -> tuple[list[list[str]], str | None]:
    by_id = {n["id"]: n for n in nodes}
    for n in nodes:
        for d in n.get("deps", []):
            if d not in by_id:
                return [], f"Unknown dependency '{d}' referenced by '{n['id']}'"
    remaining = {n["id"] for n in nodes}
    scheduled: set[str] = set()
    waves: list[list[str]] = []
    while remaining:
        ready = [
            n["id"] for n in nodes
            if n["id"] in remaining and all(d in scheduled for d in n.get("deps", []))
        ]
        if not ready:
            return [], f"Cycle detected among nodes: {sorted(remaining)}"
        wave: list[str] = []
        for nid in ready:
            cand = by_id[nid]
            if not uncapped:
                wave_heavy = cand.get("heavy", False) or any(by_id[w].get("heavy", False) for w in wave)
                cap = max(1, max_k_heavy if wave_heavy else max_k_ro)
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


def compute_metrics(state: dict) -> dict:
    tasks = state.get("tasks", [])
    done = [t for t in tasks if t.get("status") == "completed"]
    n = len(done)
    w0s = int(state.get("w0s", 1))
    if n == 0:
        return {
            "FTR": 1.0, "FPR": 0, "SCR": 0, "ECE": 1.0, "CDO": 0.0, "CHS": "100%",
            "W0S": w0s, "MSS": "100%", "FFV": 0, "completed": 0, "total": len(tasks),
        }
    ftr = round(sum(1 for t in done if t.get("outcome") == "OK") / n, 2)
    fpr = sum(int(t.get("fpr_escapes", 0)) for t in done)
    scr = sum(int(t.get("scr_conflicts", 0)) for t in done)
    est_sum = sum(int(t.get("est_s", 0)) for t in done if int(t.get("est_s", 0)) > 0)
    act_sum = sum(int(t.get("actual_s", 0)) for t in done if int(t.get("est_s", 0)) > 0)
    ece = round(act_sum / est_sum, 2) if est_sum > 0 else 1.0
    cdo = round(sum(1 for t in done if t.get("is_meta")) / n, 2)
    chs_pct = int(round(100 * sum(1 for t in done if t.get("chs_ok", True)) / n))
    micro_ok = sum(
        1 for t in done
        if int(t.get("actual_s", 0)) <= 180 and int(t.get("turns_used") or t.get("est_turns", 6)) <= 12
    )
    mss_pct = int(round(100 * micro_ok / n))
    failed_times = sorted(int(t.get("actual_s", 0)) for t in done if t.get("outcome") in ("PARTIAL", "BLOCKED"))
    ffv = failed_times[len(failed_times) // 2] if failed_times else 0
    return {
        "FTR": ftr, "FPR": fpr, "SCR": scr, "ECE": ece, "CDO": cdo, "CHS": f"{chs_pct}%",
        "W0S": w0s, "MSS": f"{mss_pct}%", "FFV": ffv, "completed": n, "total": len(tasks),
    }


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
    raw_rem = sum(
        max((int(by_id[nid]["est_s"]) for nid in w if nid in by_id and by_id[nid].get("status") != "completed"), default=0)
        for w in waves
    )
    return int(round(raw_total * buf)), int(round(raw_rem * buf))


def build_todos(state: dict, closed: bool = False) -> dict:
    tasks = state.get("tasks", [])
    total_est, rem_est = critical_path_times(state)
    items = []
    for t in tasks:
        est = fmt_dur(t.get("est_s", 0))
        title = t["title"]
        active_t = t.get("active_title") or title
        st = t.get("status", "pending")
        if st == "completed":
            out = t.get("outcome", "OK")
            act = fmt_dur(t.get("actual_s", 0))
            label = f"[{out}] {title} | done {act}, est {est}"
            items.append({"content": label, "status": "completed", "active_form": label})
        elif st == "in_progress":
            items.append({"content": f"[est ~{est}] {title}", "status": "in_progress", "active_form": f"[est ~{est}] {active_t}"})
        else:
            items.append({"content": f"[est ~{est}] {title}", "status": "pending", "active_form": f"[est ~{est}] {active_t}"})
    if closed:
        act_total = fmt_dur(max(1, time.time() - state["t_start"]))
        fin = f"[OK] Completion [Done: {act_total} | Est: {fmt_dur(total_est)}]"
        items.append({"content": fin, "status": "completed", "active_form": fin})
    else:
        fin = f"Completion [Est: {fmt_dur(total_est)} | Rem: {fmt_dur(rem_est)}]"
        items.append({"content": fin, "status": "pending", "active_form": fin})
    return {"todos": items}


def render_dispatch_prompt(run_dir: str, state: dict, node: dict) -> dict:
    by_id = {t["id"]: t for t in state.get("tasks", [])}
    nid = node["id"]
    persona = node.get("persona") or "wow-exec-stage-executor.md"
    role = short_role(persona)
    is_scrum = persona == "wow-exec-scrum-master.md"
    write_pkt = (
        f"{run_dir}/sync/{nid}-scrum.md"
        if is_scrum
        else f"{run_dir}/handoffs/{nid}-{role}.md"
    )
    read_pkts: list[str] = []
    for d in node.get("deps", []):
        up = by_id.get(d)
        if up and up.get("write_packet"):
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
    prompt = (
        f"1. Call `view` on `{CONTAINER_SKILL_DIR}/personas/{persona}` and obey its boundaries, circuit breaker, and receipt rules.\n"
        f"2. Execute ONLY this Node Brief:\n"
        f"NODE_ID: {nid} | PERSONA: {role} | RUN_BUS: {run_dir}\n"
        f"GOAL: {goal}\n"
        f"READ_PACKETS: {read_str}\n"
        f"WRITE_PACKET: {write_pkt} (<={cap_lines} lines; redirect stdout >20L to {run_dir}/raw/{nid}-{role}.log)\n"
        f"ALLOWED_SCOPE: {allowed}\n"
        f"FORBIDDEN_SCOPE: {forbidden}\n"
        f"DONE_CHECK: {done_chk}\n"
        f"BUDGET: max_turns={node.get('est_turns', 8)} | max_same_error_retries=2 -> on limit STOP immediately, log blocker in packet, return BLOCKED."
    )
    return {"node_id": nid, "persona": persona, "write_packet": write_pkt, "prompt": prompt}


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


def write_ledger(run_dir: str, state: dict) -> None:
    m = compute_metrics(state)
    total_est, rem_est = critical_path_times(state)
    sigs = "; ".join(state.get("user_signals", [])) or "none"
    decs = "; ".join(state.get("decisions", [])) or "none"
    lines = [
        f"GOAL: {state['goal']} | TIER: {state['tier']} | T_START: {int(state['t_start'])} | MAX_K: {state.get('max_parallel_k', 4)}",
        f"E2E_FORECAST: est_wall_s={total_est} ({fmt_dur(total_est)}) | rem={fmt_dur(rem_est)} | waves={len(state.get('waves', []))} | risk={state.get('risk_hypothesis', 'none')}",
        f"DECISIONS: {decs}",
        f"USER_SIGNALS: {sigs}",
        "TASKS:",
    ]
    for t in state.get("tasks", []):
        st = t.get("status", "pending")
        extra = f"act={t.get('actual_s')}s outcome={t.get('outcome')}" if st == "completed" else st
        deps = ",".join(t.get("deps", [])) or "-"
        lines.append(f"- {t['id']}: {t['title']} (deps={deps}, est={t['est_s']}s, {extra})")
    lines.append(
        f"TELEMETRY: FTR={m['FTR']} | FPR={m['FPR']} | SCR={m['SCR']} | ECE={m['ECE']} | CDO={m['CDO']} | CHS={m['CHS']} | W0S={m['W0S']} | MSS={m['MSS']} | FFV={m['FFV']}s | done={m['completed']}/{m['total']}"
    )
    (Path(run_dir) / "ledger.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def load_state(run_dir: str) -> dict:
    return json.loads((Path(run_dir) / "state.json").read_text(encoding="utf-8"))


def save_state(run_dir: str, state: dict) -> None:
    p = Path(run_dir) / "state.json"
    tmp = Path(run_dir) / "state.json.tmp"
    tmp.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    tmp.replace(p)
    write_ledger(run_dir, state)


def build_retro_data(state: dict, hist_path: Path) -> dict:
    now = int(time.time())
    t_start = int(state["t_start"])
    act_s = max(1, now - t_start)
    est_s, _ = critical_path_times(state)
    est_s = max(1, est_s)
    e2e_ratio = round(act_s / est_s, 2)
    m = compute_metrics(state)
    tasks = state.get("tasks", [])
    priors = state.get("priors") or parse_baselines(DEFAULT_BASELINES)

    # Counterfactual min-wave DAG (unconstrained K, still respecting deps & disjoint write scopes)
    cf_waves, _ = schedule_waves(tasks, 99, 99, uncapped=True) if tasks else ([], None)
    exec_waves = state.get("waves", [])
    wave_drift = len(exec_waves) - len(cf_waves)

    # History scan: multi-container overlap & prior mutation regression
    history = []
    if hist_path.is_file():
        for ln in hist_path.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                try:
                    history.append(json.loads(ln))
                except json.JSONDecodeError:
                    pass
    my_host = socket.gethostname()
    overlap = any(
        h.get("container") and h.get("container") != my_host
        and int(h.get("ts_start", 0)) < now and int(h.get("ts_end", 0)) > t_start
        for h in history[-20:]
    )
    regression_warning = None
    recent_muts = [h for h in history[-10:] if h.get("skill_mutation") and h.get("skill_mutation") != "none"]
    if len(recent_muts) >= 1:
        last_mut = recent_muts[-1]["skill_mutation"]
        after = history[history.index(recent_muts[-1]):]
        bad = [h for h in after if float(h.get("ftr", 1.0)) < 0.75 or float(h.get("e2e_ratio", 1.0)) > 1.6]
        if len(bad) >= 2:
            regression_warning = f"ROLLBACK_CANDIDATE: '{last_mut}' preceded {len(bad)} degraded runs"

    # Survivorship-free damped baseline candidates (0.7 * old + 0.3 * obs)
    candidate_updates: dict[str, float] = {}
    if len(history) >= 1 and not overlap:
        healthy_turns = [
            (int(t["actual_s"]) / max(1, int(t["turns_used"])))
            for t in tasks
            if t.get("status") == "completed" and t.get("outcome") == "OK" and t.get("turns_used")
        ]
        if healthy_turns:
            obs_spt = sorted(healthy_turns)[len(healthy_turns) // 2]
            old_spt = float(priors.get("sec_per_turn_baseline", 14.0))
            candidate_updates["sec_per_turn_baseline"] = round(0.7 * old_spt + 0.3 * obs_spt, 2)
        tier_key = f"{state.get('tier', 'T2').lower()}_e2e_buffer"
        old_buf = float(priors.get(tier_key, 1.30))
        obs_buf = max(0.8, min(2.5, old_buf * e2e_ratio))
        candidate_updates[tier_key] = round(0.7 * old_buf + 0.3 * obs_buf, 2)

    positive_outliers = [
        t["id"] for t in tasks
        if t.get("status") == "completed" and t.get("outcome") == "OK"
        and int(t.get("est_s", 0)) > 0 and (int(t.get("actual_s", 0)) / int(t["est_s"])) < 0.5
    ]
    feedback = state.get("skill_feedback", [])
    user_sigs = state.get("user_signals", [])
    closeout_req = (
        state.get("tier") in ("T2", "T3")
        or not (0.75 <= e2e_ratio <= 1.35)
        or m["FTR"] < 1.0 or m["FPR"] > 0 or m["SCR"] > 0
        or m["W0S"] == 0 or int(m["MSS"].rstrip("%")) < 80 or m["FFV"] > 120
        or bool(user_sigs) or bool(feedback)
    )
    return {
        "t_start": t_start,
        "t_end": now,
        "est_s": est_s,
        "act_s": act_s,
        "e2e_ratio": e2e_ratio,
        "metrics": m,
        "executed_waves": exec_waves,
        "counterfactual_min_waves": cf_waves,
        "extra_waves_over_min": wave_drift,
        "container_overlap_detected": overlap,
        "regression_warning": regression_warning,
        "damped_baseline_candidates": candidate_updates,
        "positive_outlier_nodes": positive_outliers,
        "skill_feedback": feedback,
        "user_signals": user_sigs,
        "closeout_required": closeout_req,
    }


def handle_call(name: str, args: dict) -> dict:
    if name == "wow_init":
        raw_sid = re.sub(r"[^a-zA-Z0-9_-]", "", str(args.get("sid8") or ""))[:8]
        sid8 = raw_sid or time.strftime("%H%M%S")
        priors = parse_baselines(DEFAULT_BASELINES)
        run_dir = f"/tmp/wow-{sid8}-{slugify(args['goal'])}"
        for sub in ("handoffs", "sync", "raw"):
            (Path(run_dir) / sub).mkdir(parents=True, exist_ok=True)
        state = {
            "sid": sid8,
            "goal": args["goal"],
            "tier": args["tier"],
            "risk_hypothesis": args.get("risk_hypothesis") or "none",
            "max_parallel_k": int(args.get("max_parallel_k") or priors["max_parallel_k_readonly"]),
            "priors": priors,
            "t_start": int(time.time()),
            "tasks": [],
            "waves": [],
            "active_wave_ids": [],
            "wave_seq": 0,
            "user_signals": [],
            "decisions": [],
            "skill_feedback": [],
        }
        save_state(run_dir, state)
        return {"run_dir": run_dir, "sid8": sid8, "t_start": state["t_start"], "priors": priors, "ledger": f"{run_dir}/ledger.md"}

    run_dir = args["run_dir"]
    state = load_state(run_dir)
    priors = state.get("priors") or parse_baselines(DEFAULT_BASELINES)

    if name == "wow_plan_dag":
        max_k = int(args.get("max_parallel_k") or state.get("max_parallel_k") or priors["max_parallel_k_readonly"])
        state["max_parallel_k"] = max_k
        spt = float(priors.get("sec_per_turn_baseline", 14.0))
        existing_list = state.get("tasks", [])
        existing = {t["id"]: t for t in existing_list}
        incoming_ids = {n["id"] for n in args["nodes"]}
        # Preserve already completed or in_progress tasks during rolling-horizon expansion!
        merged: list[dict] = [
            t for t in existing_list
            if t["id"] not in incoming_ids and t.get("status") in ("completed", "in_progress")
        ]
        oversize: list[str] = []
        for n in args["nodes"]:
            nid = n["id"]
            persona = n.get("persona", "wow-exec-stage-executor.md")
            heavy = bool(n.get("heavy", False))
            if "est_turns" in n and n["est_turns"] is not None:
                est_turns = int(n["est_turns"])
            elif any(k in n for k in ("reads", "edits", "checks")):
                est_turns = int(n.get("reads", 2)) + int(n.get("edits", 0)) + int(n.get("checks", 0)) + 3
            else:
                est_turns = 6
            if "est_s" in n and n["est_s"] is not None:
                est_s = int(n["est_s"])
            else:
                chk_s = int(n.get("checks", 0)) * (25 if heavy else 10)
                est_s = int(round(est_turns * spt + chk_s))
            if est_s > 180 or est_turns > 12:
                oversize.append(f"{nid}: SPLIT_REQUIRED — brutally narrow to 1 file/question <=12 turns / <=180s (got est_s={est_s}, est_turns={est_turns})")
            prev = existing.get(nid, {})
            role = short_role(persona)
            default_pkt = f"{run_dir}/sync/{nid}-scrum.md" if persona == "wow-exec-scrum-master.md" else f"{run_dir}/handoffs/{nid}-{role}.md"
            merged.append({
                "id": nid,
                "title": n["title"],
                "active_title": n.get("active_title") or n["title"],
                "persona": persona,
                "goal": n.get("goal") or n["title"],
                "deps": list(n.get("deps", [])),
                "write_scope": list(n.get("write_scope", [])),
                "forbidden_scope": n.get("forbidden_scope"),
                "done_check": n.get("done_check"),
                "heavy": heavy,
                "est_s": est_s,
                "est_turns": est_turns,
                "is_meta": is_meta_node(n),
                "write_packet": prev.get("write_packet") or default_pkt,
                "status": prev.get("status", "pending"),
                "outcome": prev.get("outcome"),
                "started_at": prev.get("started_at"),
                "actual_s": prev.get("actual_s"),
                "turns_used": prev.get("turns_used"),
                "fpr_escapes": prev.get("fpr_escapes", 0),
                "scr_conflicts": prev.get("scr_conflicts", 0),
                "chs_ok": prev.get("chs_ok", True),
            })
        waves, err = schedule_waves(merged, max_k, int(priors.get("max_parallel_k_heavy", 2)))
        if err:
            return {"error": err}
        start_small_warning = None
        if "w0s" not in state:
            by_id_m = {t["id"]: t for t in merged}
            w0 = [by_id_m[i] for i in waves[0]] if waves else []
            w0_ok = (
                len(merged) <= 3
                and all(not t.get("write_scope") and t["est_s"] <= 105 and t["est_turns"] <= 6 for t in w0)
            )
            state["w0s"] = 1 if w0_ok else 0
            if not w0_ok:
                start_small_warning = (
                    "UPFRONT_OVERPLANNING (W0S=0): Start with Wave 0 read-only micro-analysis (<=3 initial nodes, <=90s, <=6 turns) before planning execution waves."
                )
        state["tasks"] = merged
        state["waves"] = waves
        save_state(run_dir, state)
        total_est, rem_est = critical_path_times(state)
        return {
            "waves": waves,
            "critical_path_est_s": total_est,
            "remaining_est_s": rem_est,
            "w0s": state["w0s"],
            "start_small_warning": start_small_warning,
            "oversize_warnings": oversize,
            "todos_payload": build_todos(state),
        }

    if name == "wow_next_wave":
        tasks = state.get("tasks", [])
        m = compute_metrics(state)
        ok_ids = {t["id"] for t in tasks if t.get("status") == "completed" and t.get("outcome") == "OK"}
        pending = [t for t in tasks if t.get("status") == "pending"]
        ready_candidates = [t for t in pending if all(d in ok_ids for d in t.get("deps", []))]
        max_k_ro = max(1, int(state.get("max_parallel_k", priors["max_parallel_k_readonly"])))
        max_k_hv = max(1, int(priors.get("max_parallel_k_heavy", 2)))
        wave_nodes: list[dict] = []
        for t in ready_candidates:
            wave_heavy = t.get("heavy", False) or any(w.get("heavy", False) for w in wave_nodes)
            if len(wave_nodes) >= (max_k_hv if wave_heavy else max_k_ro):
                continue
            if any(scopes_overlap(t.get("write_scope", []), w.get("write_scope", [])) for w in wave_nodes):
                continue
            wave_nodes.append(t)
        partials = [t["id"] for t in tasks if t.get("status") == "completed" and t.get("outcome") == "PARTIAL"]
        blocked = [t["id"] for t in tasks if t.get("status") == "completed" and t.get("outcome") == "BLOCKED"]
        all_done = all(t.get("status") == "completed" for t in tasks) and len(tasks) > 0
        last_wave = state.get("last_completed_wave_ids", [])
        by_id = {t["id"]: t for t in tasks}
        last_had_multi_non_scrum = (
            len(last_wave) >= 2
            and not any(by_id.get(i, {}).get("persona") == "wow-exec-scrum-master.md" for i in last_wave)
            and not any(t.get("persona") == "wow-exec-scrum-master.md" for t in wave_nodes)
        )
        return {
            "ready_node_ids": [t["id"] for t in wave_nodes],
            "recommended_timer_s": wave_timer_s(wave_nodes, priors, m["ECE"]) if wave_nodes else 0,
            "needs_scrum_sync": last_had_multi_non_scrum or m["SCR"] >= 1,
            "partial_nodes": partials,
            "blocked_nodes": blocked,
            "all_done": all_done,
            "metrics": m,
            "control_actions": control_actions(state, m),
        }

    if name == "wow_wave_start":
        ids = list(args.get("node_ids") or ([args["task_id"]] if args.get("task_id") else []))
        if not ids:
            return {"error": "Provide node_ids or task_id"}
        by_id = {t["id"]: t for t in state["tasks"]}
        missing = [i for i in ids if i not in by_id]
        if missing:
            return {"error": f"Unknown node id(s): {missing}"}
        now = time.time()
        state["wave_seq"] = int(state.get("wave_seq", 0)) + 1
        timer_name = f"wow-w{state['wave_seq']}"
        state["active_timer_name"] = timer_name
        state["active_wave_ids"] = ids
        primary = ids[0]
        dispatches = []
        for t in state["tasks"]:
            if t["id"] in ids:
                t["started_at"] = now
                t["status"] = "in_progress" if t["id"] == primary else "pending"
                d = render_dispatch_prompt(run_dir, state, t)
                t["write_packet"] = d["write_packet"]
                dispatches.append(d)
            elif t["status"] == "in_progress":
                t["status"] = "pending"
        save_state(run_dir, state)
        m = compute_metrics(state)
        topic = ", ".join(by_id[i]["title"].lower() for i in ids[:2])
        return {
            "started_ids": ids,
            "timer_name": timer_name,
            "recommended_timer_s": wave_timer_s([by_id[i] for i in ids], priors, m["ECE"]),
            "waiting_phrase": f"Waiting on {topic}.",
            "dispatches": dispatches,
            "todos_payload": build_todos(state),
        }

    if name == "wow_wave_done":
        tid = args["task_id"]
        found = None
        for t in state["tasks"]:
            if t["id"] == tid:
                now = time.time()
                started = t.get("started_at") or now
                is_scrum = t.get("persona") == "wow-exec-scrum-master.md"
                pkt_ok, pkt_lines, fbs = inspect_packet_on_disk(t.get("write_packet"), is_scrum)
                raw_out = str(args["outcome"]).upper()
                t["status"] = "completed"
                t["outcome"] = "OK" if raw_out == "PASS" else raw_out
                t["actual_s"] = max(1, int(round(now - started)))
                t["turns_used"] = args.get("turns_used")
                t["fpr_escapes"] = int(args.get("fpr_escapes", 0))
                t["scr_conflicts"] = int(args.get("scr_conflicts", 0))
                t["chs_ok"] = pkt_ok
                t["packet_lines"] = pkt_lines
                for fb in fbs:
                    entry = f"[{tid}] {fb}"
                    if entry not in state.setdefault("skill_feedback", []):
                        state["skill_feedback"].append(entry)
                found = t
                break
        if found is None:
            return {"error": f"Unknown task_id: {tid}"}
        # If parallel wave siblings are still running, promote the next sibling to in_progress!
        active_wave = state.get("active_wave_ids", [])
        still_running = [
            t for t in state["tasks"]
            if t["id"] in active_wave and t.get("status") != "completed"
        ]
        if still_running:
            still_running[0]["status"] = "in_progress"
        save_state(run_dir, state)
        m = compute_metrics(state)
        wave_complete = len(still_running) == 0
        if wave_complete and active_wave:
            state["last_completed_wave_ids"] = list(active_wave)
            state["active_wave_ids"] = []
            save_state(run_dir, state)
        return {
            "task_id": tid,
            "actual_s": found["actual_s"],
            "packet_verified_on_disk": found["chs_ok"],
            "packet_lines": found.get("packet_lines", 0),
            "wave_complete": wave_complete,
            "waiting_on_ids": [t["id"] for t in still_running],
            "next_action": (
                f"CANCEL_TIMER ({state.get('active_timer_name')}) AND CALL wow_next_wave"
                if wave_complete
                else "KEEP_WAITING (output waiting_phrase and end turn)"
            ),
            "cancel_timer_name": state.get("active_timer_name") if wave_complete else None,
            "metrics": m,
            "control_actions": control_actions(state, m),
            "todos_payload": build_todos(state),
        }

    if name == "wow_log_signal":
        if args.get("user_signal"):
            state.setdefault("user_signals", []).append(str(args["user_signal"]))
        if args.get("decision"):
            state.setdefault("decisions", []).append(str(args["decision"]))
        save_state(run_dir, state)
        return {"ok": True, "user_signals": state.get("user_signals", []), "decisions": state.get("decisions", [])}

    if name == "wow_retro_report":
        hist = Path(args.get("history_path") or DEFAULT_HISTORY)
        return build_retro_data(state, hist)

    if name == "wow_closeout":
        skill_root = Path(args.get("skill_dir") or SKILL_DIR)
        hist = Path(args.get("history_path") or DEFAULT_HISTORY)
        violations = verify_skill_line_caps(skill_root)
        if violations:
            return {"error": f"Hard line-cap violation(s) — compress before closeout: {violations}"}
        retro = build_retro_data(state, hist)
        applied_baselines = []
        if args.get("apply_baseline_updates", True) and retro["damped_baseline_candidates"]:
            applied_baselines = update_baselines_file(skill_root / "calibration" / "wow-baselines.md", retro["damped_baseline_candidates"])
            recheck = verify_skill_line_caps(skill_root)
            if recheck:
                return {"error": f"Line-cap violation after baseline update: {recheck}"}
        m = retro["metrics"]
        record = {
            "ts_start": retro["t_start"],
            "ts_end": retro["t_end"],
            "container": socket.gethostname(),
            "sid": state["sid"],
            "domain": args["domain"],
            "tier": state["tier"],
            "est_s": retro["est_s"],
            "act_s": retro["act_s"],
            "e2e_ratio": retro["e2e_ratio"],
            "ftr": m["FTR"],
            "fpr": m["FPR"],
            "scr": m["SCR"],
            "cdo": m["CDO"],
            "w0s": m["W0S"],
            "mss": m["MSS"],
            "ffv_s": m["FFV"],
            "surprise": args["surprise"],
            "skill_mutation": args["skill_mutation"],
            "expected_effect": args["expected_effect"],
        }
        hist.parent.mkdir(parents=True, exist_ok=True)
        with open(hist, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        mut_desc = args["skill_mutation"]
        if applied_baselines:
            mut_desc += f" (baselines: {', '.join(applied_baselines)})"
        footer = (
            f"E2E Forecast vs Actual: ~{fmt_dur(retro['est_s'])} vs ~{fmt_dur(retro['act_s'])} ({retro['e2e_ratio']}x). "
            f"Metrics: FTR={m['FTR']}, FPR={m['FPR']}, SCR={m['SCR']}, ECE={m['ECE']}, CDO={m['CDO']}, CHS={m['CHS']}, W0S={m['W0S']}, MSS={m['MSS']}, FFV={m['FFV']}s. "
            f"Skill Evolution Persisted: {mut_desc}."
        )
        return {"record": record, "applied_baselines": applied_baselines, "footer": footer, "todos_payload": build_todos(state, closed=True)}

    return {"error": f"Unknown tool: {name}"}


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
            send({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": params.get("protocolVersion", "2024-11-05"),
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "wow", "version": "2.0.0"},
                },
            })
        elif method == "ping":
            send({"jsonrpc": "2.0", "id": req_id, "result": {}})
        elif method == "tools/list":
            send({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            try:
                payload = handle_call(params.get("name", ""), params.get("arguments") or {})
            except Exception as exc:
                payload = {"error": str(exc)}
            send({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(payload)}], "isError": "error" in payload},
            })
        else:
            send({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}})


if __name__ == "__main__":
    main()
