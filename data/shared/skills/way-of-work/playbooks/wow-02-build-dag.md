<!-- way-of-work skill set | kind: manager playbook (phase 02) | human docs: ../README.md -->
# Phase 02: Peer Bus Init, Estimation & Parallel DAG Construction (<=45 Lines)

## 1. Initialize Container-Local Peer Context Bus
Run once per session (`<run_id>` = `<sid8>-<goal-slug>`):
`t_start=$(date +%s) && mkdir -p /tmp/wow-<run_id>/{handoffs,sync,raw}`
All mid-run orchestration state lives inside `/tmp/wow-<run_id>/` (zero target-repo clutter, zero mid-run writes to `<skill_dir>/`).

## 2. Build the Parallel DAG & Prove Disjoint Writes
- On **T1**: Manager drafts the 2–3 node DAG directly using `calibration/wow-baselines.md` (`view` once), dispatching `wow-exec-stage-executor.md` and gating with `wow-qa-stage-verifier.md`.
- On **T2 / T3**: Dispatch `wow-plan-dag-decomposer.md`, then `wow-plan-flow-estimator.md` (on T3, gate with `wow-qa-peer-critic.md`).
- **Parallel Wave Law:** Group all dependency-ready nodes into the earliest wave up to `max_parallel_k`. Two write nodes may share a wave **iff** their target workspace paths AND side effects (lockfiles, global configs, shared build artifacts) have **zero intersection**. Put shared wiring/harmonization in a downstream `wow-exec-integrator.md` node.
- **`wow-exec-scrum-master.md` Sync Placement:** Insert a `wow-exec-scrum-master.md` node after any wave with `>=2` parallel agents feeding downstream work, or before `wow-exec-integrator.md`. Skip it on simple `1 -> 1` edges (pass the upstream `handoffs/*.md` path directly).

## 3. Upfront E2E Forecast & Pre-Dispatch Scope Gate
- **Pre-Dispatch Split Gate:** Any node estimating `>20` turns or `>480s` solo work is **rejected** (`SPLIT_REQUIRED`) and sliced into smaller nodes before Wave 1 starts.
- **Model-Adaptive Auto-Shrink:** Default node scope is 1–3 coupled artifacts (~5–10 min). If any subagent later returns `PARTIAL` or drifts out of scope, immediately shrink remaining nodes **2x** (1 artifact/section per node).

## 4. Write `/tmp/wow-<run_id>/ledger.md` (`<=35` Lines, Compression Insurance)
Re-`view` `ledger.md` after any context compaction or user pause:
```markdown
GOAL: <1-line goal> | TIER: T1|T2|T3 | T_START: <epoch_s>
E2E_FORECAST: est_wall_s=<N> | est_waves=<W> | est_runs=<R> | risk_hypothesis=<#1 predicted bottleneck>
DECISIONS_AND_ASSUMPTIONS: <bulleted defaults or user answers>
WAVES:
- W1 [timer=<s_est> K=<k>]: N1a(plan-context-scout, deps=-, scope=READ_ONLY, turns=6, status=PENDING) ...
- W1-sync: S1(exec-scrum-master, deps=N1a..N1b, status=PENDING)
TELEMETRY: FTR=1.00 | FPR=0 | SCR=0 | ECE=1.00 | CDO=0.00 | CHS=100% | completed=0 | meta_runs=0 | total_runs=0
```
