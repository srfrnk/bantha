<!-- way-of-work skill set | kind: manager playbook (phase 02) | human docs: ../README.md -->
# Phase 02: Peer Bus Init, Estimation & Parallel DAG Construction (<=45 Lines)

## 1. Rolling-Horizon Micro-DAG (`wow` MCP Owns All Math & Scheduling)
1. Call `wow_init(sid8, goal, tier, risk_hypothesis)` — creates `/tmp/wow-<sid8>-<goal>/{handoffs,sync,raw}`, loads `wow-baselines.md` priors, stamps `t_start`, and writes `state.json` + `ledger.md`.
2. **Start Small (Wave 0 First, Expand on Rolling Horizon):** Do **NOT** register speculative future waves upfront (`W0S=1` requires `<=3` initial nodes starting with read-only Wave-0 recon `<=90s`, `<=6` turns). When Wave 0 finishes, re-call `wow_plan_dag` with the newly proven downstream micro-nodes (`wow_plan_dag` automatically preserves already-completed nodes!).
3. **Brutal Micro-Scoping (`<=12` Turns / `<=180s`):** Give every node **1 narrow question or 1 file/symbol cluster** (if a title joins two modules/topics with `"and"`, split into 2 parallel nodes!). Split any `SPLIT_REQUIRED` warning before dispatch.

## 2. Decomposition Judgment (What the LLM Decides)
- **T1:** Manager defines Wave-0 `wow-plan-context-scout.md`, then expands to `wow-exec-stage-executor.md` -> `wow-qa-stage-verifier.md`.
- **T2 / T3:** Dispatch `wow-plan-dag-decomposer.md` (+ `wow-plan-flow-estimator.md` when artifact sizes/check costs are unmeasured; on T3, challenge with `wow-qa-peer-critic.md`).
- **True Side-Effect Independence:** List every touched file AND shared side effect (lockfiles, global configs, build outputs) in `write_scope` so `wow_plan_dag` separates colliding writers automatically; route shared wiring/harmonization to a downstream `wow-exec-integrator.md` node.
- **Scrum Sync & Shared Runtime Broadcast:** Include a `wow-exec-scrum-master.md` node after any `>=2`-agent wave feeding downstream work (skip on `1 -> 1` edges). Have Wave-1 scouts check shared runtime/test-runner availability once so `scrum-master` broadcasts it to all downstream nodes.

## 3. Recording Decisions & User Nudges (`wow_log_signal`)
Never hand-edit `ledger.md`. Call `wow_log_signal(run_dir, decision=..., user_signal=...)` whenever choosing a reversible default, receiving a user answer, or logging a mid-run user nudge/question (`USER_SIGNALS` for Phase 06 retro). Re-`view` `ledger.md` after any context compaction.
