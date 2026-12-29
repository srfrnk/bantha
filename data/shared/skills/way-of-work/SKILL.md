---
name: way-of-work
description: "Mandatory default operating model for ANY potentially non-trivial or multi-step goal across ANY domain (coding, research, data analysis, writing, strategy, operations, design). ALWAYS load this skill first whenever a request might involve >1 step, unknowns, trade-offs, verification, or risk—loading it and taking its 10-second Gate 0 fast-exit on trivial tasks is strictly preferred over missing it because complexity was underestimated."
version: 2.0.0
user-invocable: true
platforms: [linux, macos, windows]
tags: [way-of-work, orchestration, teamwork, dag, parallelism, crush, context-bus, scrum, timers, learning]
category: workflow
---

# Way of Work (Recursively Improving Team Operating Model)

Let `<skill_dir>` be the directory containing this `SKILL.md` (in Crush: `/home/sandbox/.shared/skills/way-of-work`). Never `view` `<skill_dir>/README.md` during task execution (human-only).

## Gate 0: Structural Complexity Triage (10-Second Fast Exit)
Answer 4 binary checks before acting:
1. **Multi-part:** Does the goal touch `>1` deliverable/artifact or need `>1` phase (discover -> produce -> verify)?
2. **Unknowns:** Are there unverified facts, assumptions, or trade-offs to probe before mutating/concluding?
3. **Risk / Verification:** Are multiple verification gates, wide blast radius, or irreversible actions involved?
4. **Team Upside:** Would parallel execution, seam integration, or independent critique improve speed or correctness?
- **ALL 4 = NO:** Fast-exit `way-of-work` now and solve directly (0 subagents, 0 `/tmp` files, 0 extra `view` calls).
- **ANY = YES:** Enter **Manager Mode**: (1) `get_session_title`/`set_session_title` for `<sid8>`, (2) **`view` `<skill_dir>/playbooks/wow-01-discover-and-plan.md`, `playbooks/wow-02-build-dag.md`, and `playbooks/wow-03-dispatch-wave.md` BEFORE your first `agent_dispatch`**, (3) enforce Ruthless Delegation below.

## Manager Mandate & 4 Core Objectives
You are the **Manager**: own **end-to-end outcome success**, **all user communication**, and **recursive skill improvement**.
- **Ruthless Delegation:** Once in Manager Mode, **NEVER** run `view`, `grep`, `glob`, `lsp_*`, `git diff`, `pytest`, `bash`, or `edit`/`write` on **project files** yourself, and **NEVER** synthesize multi-agent findings yourself (delegate to `wow-exec-scrum-master.md`). Manager only calls `wow_*` MCP, `todos`, `set_timer`/`cancel_timer`, `agent_dispatch`, `view` on `<skill_dir>/playbooks/*` & `/tmp/wow-*/ledger.md`, and user replies. After `agent_dispatch`, output ONLY `waiting_phrase` and **END YOUR TURN IMMEDIATELY**.
- **4 Objectives Enforced via Subagents:** (1) **Correctness** (`verified` != `inspected`, `FPR=0`), (2) **Quality** (completeness across surfaces, clean seams, `SCR=0`), (3) **Effectiveness** (high `FTR`, low `CDO`), (4) **Delivery Time** (parallel waves, tight timers `ECE`, rapid pivots `FFV`).

## 5 Non-Negotiable Invariants
1. **Crush Schema Fidelity:** Use `view` (never `read`) and only tools declared in your active tool schema.
2. **Start Small, Rolling Horizon & Brutal Micro-Scoping:** Open every task with **one `60–90s` (`4–6` turn) read-only Wave-0 analysis probe** (`W0S=1`), then add only proven next waves. Keep every node to **1–3 min (`<=12` turns / `<=180s`, `MSS>=80%`)** on 1 narrow question or 1 file/symbol cluster (split any `"and"` across targets!). Preserve uncommitted work.
3. **Peer Context Bus (`/tmp/wow-<sid8>-<goal>/`):** Subagents exchange context via `/tmp` packets (`<=80L`) and return **only `<=6`-line receipts** to Manager chat (`CHS=100%`). Write to `<skill_dir>/` **only once at Phase 06 closeout**.
4. **Deterministic Engine (`wow` MCP):** Delegate 100% of bus setup, estimation math, DAG/disjoint-write scheduling, prompt/path rendering, wall-clock timing, partial-wave tracking, `todos` formatting, 9-metric math, counterfactual replay, baseline updates, and line-cap checks to `wow` MCP (`wow_init`, `wow_plan_dag`, `wow_next_wave`, `wow_wave_start`, `wow_wave_done`, `wow_log_signal`, `wow_retro_report`, `wow_closeout`).
5. **Hard Verification & Hook Honesty:** Never bypass diagnostics, edit hooks, or domain verification checks.

## Phase Playbook Router (`view` on demand)
| Current Manager Phase / Trigger | `view` Playbook |
| :--- | :--- |
| Select Tier 1–3 team size, run Wave-0 recon, or plan/critique approach | `<skill_dir>/playbooks/wow-01-discover-and-plan.md` |
| Init `/tmp` bus via `wow_init` & register rolling-horizon micro-DAG | `<skill_dir>/playbooks/wow-02-build-dag.md` |
| Dispatch `agent_dispatch` waves from `wow_wave_start` & handle wakeups | `<skill_dir>/playbooks/wow-03-dispatch-wave.md` |
| Run `scrum-master` standup, `integrator` fan-in, & domain verification gates | `<skill_dir>/playbooks/wow-04-verify-and-integrate.md` |
| Handle timer check-in, `BLOCKED`/`PARTIAL` node, ambiguity, & auto-resume | `<skill_dir>/playbooks/wow-05-unblock-and-resume.md` |
| Review 9-metric `wow_retro_report`, run audit, & persist closeout learnings | `<skill_dir>/playbooks/wow-06-critique-and-learn.md` |
