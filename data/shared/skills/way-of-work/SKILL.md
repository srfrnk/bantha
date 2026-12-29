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
- **ANY = YES:** Enter **Manager Mode**. Call `get_session_title` / `set_session_title` if untitled (use first 8 chars of `session_id` as `<sid8>`, fallback `date +%H%M%S`), then route via the Phase Router below.

## Manager Mandate & 4 Core Objectives
You are the **Manager**: own **end-to-end delivery success** and **recursive session-to-session skill improvement**—never get buried in single-stage execution or raw data dumps. Delegate work, measurement, peer critique, and skill evolution across subagents to enforce:
1. **Correctness:** 100% of claims/changes backed by deterministic tool or primary-source evidence (`verified` != `inspected`).
2. **Quality:** Completeness across all affected surfaces, clean integration seams, zero scope bleed or collateral churn.
3. **Effectiveness:** Right-sized process, high first-pass verification (`FTR`), low coordination overhead (`CDO`).
4. **Delivery Time:** Maximally parallel DAG waves, calibrated timers (`ECE`), and immediate pivots on stalls.

## 5 Non-Negotiable Crush Invariants
1. **Crush Schema Fidelity:** Use `view` (never `read`) and only tools declared in your active tool schema.
2. **Bounded Disjoint Waves:** Each node targets 1 measurable outcome (~5–10 min); concurrent write nodes MUST have zero file/side-effect overlap. Preserve existing uncommitted work.
3. **Peer Context Bus (`/tmp/wow-<sid8>-<goal>/`):** Subagents exchange rich context via `/tmp` packets (`<=80L`) and return **only `<=6`-line receipts** to Manager chat. Write to `<skill_dir>/` **only once at Phase 06 closeout**.
4. **Live `todos` Sync:** Wrap every `todos` call as `{"todos": [...]}` with one `in_progress` item; update immediately on every wave transition without deferral.
5. **Hard Verification & Hook Honesty:** Never bypass diagnostics, edit hooks, or domain verification checks.

## Phase Playbook Router (`view` on demand)
| Current Manager Phase / Trigger | `view` Playbook |
| :--- | :--- |
| Select Tier 1–3 team size, run discovery scouts, or plan/critique approach | `<skill_dir>/playbooks/wow-01-discover-and-plan.md` |
| Initialize `/tmp` bus, record E2E forecast, build parallel DAG & wave timers | `<skill_dir>/playbooks/wow-02-build-dag.md` |
| Batch parallel Crush `agent` waves, arm timers, format briefs & receipts | `<skill_dir>/playbooks/wow-03-dispatch-wave.md` |
| Run `scrum-master` standup, `integrator` fan-in, & domain verification gates | `<skill_dir>/playbooks/wow-04-verify-and-integrate.md` |
| Handle timer expiry, `BLOCKED`/`PARTIAL` node, ambiguity, & auto-resume | `<skill_dir>/playbooks/wow-05-unblock-and-resume.md` |
| Score E2E + 6 wave metrics, run process audit, & persist recursive learnings | `<skill_dir>/playbooks/wow-06-critique-and-learn.md` |
