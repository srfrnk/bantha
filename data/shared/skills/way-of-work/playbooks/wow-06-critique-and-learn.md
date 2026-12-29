<!-- way-of-work skill set | kind: manager playbook (phase 06) | human docs: ../README.md -->
# Phase 06: Control Metrics, Audit & Recursive Skill Evolution (<=45 Lines)

## 1. Mid-Run `control_actions` (Computed Automatically by `wow_next_wave` / `wow_wave_done`)
Honor every `control_actions` code returned by `wow` MCP:
- `START_SMALL_VIOLATION_TRIM_TO_WAVE0_RECON` (`W0S == 0`): Trim speculative downstream waves; run Wave-0 read-only micro-analysis (`<=90s`, `<=6` turns) first.
- `ENFORCE_MICRO_SCOPING_SPLIT_UNDER_180S` (`MSS < 80%`): Nodes exceeded `180s` / `12` turns—slice remaining nodes into narrower 1-file/1-question micro-stages.
- `SLOW_FAILURE_LEAK_TIGHTEN_TIMERS_AND_SCOPE` (`FFV > 180s`): Failed/partial nodes ground too long before tripping—tighten wave timers (`60–90s`) and turn caps.
- `SHRINK_REMAINING_SCOPES_2X` (`FTR < 0.75`): Split remaining pending nodes into narrower 1-artifact steps via `wow_plan_dag` & scout unmapped inputs.
- `TRUST_DOWNGRADE_REQUIRE_VERIFIER_AND_CRITIC` (`FPR > 0`): Forbid self-certified waves; add `wow-qa-stage-verifier.md` + `wow-qa-peer-critic.md`.
- `PIN_SHARED_CONTRACT_VIA_SCRUM_MASTER` (`SCR >= 1`): Run `wow-exec-scrum-master.md` to pin shared types/units/schemas before downstream fan-out.
- `SCALE_TIMERS_BY_ECE` (`ECE > 1.4`): `wow` MCP auto-scales timers; lower `max_parallel_k` if host GPU contention persists.
- `REDUCE_COORDINATION_CEREMONY` (`CDO` over cap while `FTR == 1.0`): Skip optional `1->1` syncs & merge trivial single-owner steps.
- `PRUNE_OVERSIZED_PACKETS` (`CHS < 100%`): Have `scrum-master` prune `>80L` packets before downstream waves read them.

## 2. Deterministic Retro Package (`wow_retro_report`) & Closeout Flow
When `wow_next_wave` reports `all_done == true`, call `wow_retro_report(run_dir)` — Python deterministically computes E2E ratio, all 9 metrics, **counterfactual minimum-wave DAG vs executed waves**, multi-container overlap, prior-mutation regression flags, survivorship-free damped baseline candidates, `positive_outlier_nodes`, `skill_feedback`, `user_signals`, and `closeout_required`.
- If `closeout_required == true`: dispatch `wow-evo-auditor.md` -> `wow-evo-learning-curator.md`.
- If `closeout_required == false` (clean T1 run): Manager calls `wow_closeout(run_dir, domain=..., surprise="none", skill_mutation="none", expected_effect="baseline")` directly, passes `todos_payload` to `todos`, and appends `footer` to the user report.

## 3. Core Retrospective Judgment Values (What `wow-evo-auditor.md` Critiques)
1. **Start-Small, Micro-Scope & Fail-Fast Discipline (`W0S`, `MSS`, `FFV`):** Critique any upfront over-planning (`W0S == 0`), bloated `>180s`/`>12`-turn nodes (`MSS < 80%`), or slow `>120s` stalls (`FFV`) alongside `extra_waves_over_min` & `e2e_ratio`.
2. **User Signals as P0 (`user_signals`):** Turn any mid-run user correction or `"why did you..."` question into an upstream fix so the user never corrects twice.
3. **Shift-Left & Structure Over Exhortation:** Patch the earliest upstream brief/table/MCP usage gap rather than adding `"remember to..."` prose; recommend a deterministic MCP/hook check when code beats prompts.
4. **Subtraction (*Via Negativa*), Zero Redundant Discovery & Positive Outliers:** Delete non-value ceremony, eliminate `>=2` agents probing the same runtime fact, and capture winning shortcuts from `positive_outlier_nodes`.

## 4. Safe Evolution Laws (`wow_closeout` Enforces Caps, Baselines & History)
1. **Domain-Generality Routing:** Orchestration/persona/estimation fixes -> `way-of-work/`; reusable domain craft -> sibling skills (`coding-lessons`, `verify-loop`); zero repo-specific leaks. Update `README.md` only if files/roles/metrics structurally change.
2. **Sharpen Within Hard Caps (`wow_closeout` Enforced):** Compress/merge/prune weaker lines so `SKILL.md<=50`, `playbooks/*.md<=45`, `personas/*.md<=30`, `wow-baselines.md<=40`—`wow_closeout` deterministically rejects over-cap files, applies damped baseline updates, appends `wow-run-history.jsonl`, and returns the final `todos_payload` + 3-line `footer`.
