<!-- way-of-work skill set | kind: manager playbook (phase 06) | human docs: ../README.md -->
# Phase 06: Control Metrics, Audit & Recursive Skill Evolution (<=45 Lines)

## 1. Six Live Wave Control Metrics (`Metric -> Out-of-Band Threshold -> Mid-Run Action`)
| Metric | Formula (`ledger.md`) | Healthy | Automatic Mid-Run Manager Intervention |
| :--- | :--- | :--- | :--- |
| **`FTR`** | `Attempt-1 verified passes / completed nodes` | `>=0.80` | `<0.75` or 2 `PARTIAL`/`BLOCKED` -> shrink remaining node scopes 2x & scout unmapped inputs. |
| **`FPR`** | `Executor PASS claims caught failing/unverified` | `0` | `>0` -> Trust Downgrade: forbid self-certified waves; require `stage-verifier` + `peer-critic`. |
| **`SCR`** | `Cross-agent conflicts, scope bleeds, hook blocks` | `0` | `>=1` -> freeze fan-out until `scrum-master` pins shared contract in `sync/<wave>-scrum.md`. |
| **`ECE`** | `actual_wave_s / est_wave_timer_s` | `0.5-1.3` | `>1.4` uniform -> scale timers & drop `K`; lone node ceiling -> trip `wow-05` pivot immediately. |
| **`CDO`** | `(plan+est+scrum+critic+fix+evo runs)/total_runs` | `<=0.35` (`0.45` T3) | Above cap while `FTR==1.0` -> skip optional `1->1` syncs & merge trivial single-owner steps. |
| **`CHS`** | `% receipts<=6L & packets<=80L (0 chat dumps)` | `100%` | `<100%` -> `scrum-master` prunes bloated packet before downstream reads; tighten brief cap. |

## 2. End-to-End (E2E) Forecast vs Actuals & Closeout Trigger
At task completion (`t_end=$(date +%s)`), compute `actual_e2e_s = t_end - t_start`, `E2E_TIME_RATIO = actual_e2e_s / est_wall_s`, `E2E_WAVE_DRIFT = actual_waves - est_waves`, `E2E_REWORK_SHARE = fix_or_redo_runs / total_runs`, and `E2E_HYPOTHESIS_HIT` (`HIT` vs `MISSED: <surprise>`).
- **Closeout Trigger:** Run `wow-evo-auditor.md` -> `wow-evo-learning-curator.md` at the end of every T2/T3 session, and any T1 session where `E2E_TIME_RATIO` missed `[0.75, 1.35]`, `FTR < 1.0`, `FPR > 0`, `SCR > 0`, `USER_SIGNALS != none`, or non-empty `SKILL_FEEDBACK` appeared. (This is the **only** write to `<skill_dir>/`.)
- **Recalibration Guard (Survivorship-Free):** Calibrate `sec_per_turn` from healthy completed nodes whenever `wow-run-history.jsonl` is nonempty; update `tier*_e2e_buffer` across normal wave drift, skipping only external/user pause time or multi-container GPU contention spikes.

## 3. Core Retrospective Values (What `wow-evo-auditor.md` Examines)
1. **Counterfactual Critical-Path Replay:** Compare executed waves vs minimum-wave DAG given true dependencies—catch missed parallelism & extra syncs automatically.
2. **User Signals as P0 (`USER_SIGNALS`):** Treat any mid-run user correction, confusion, or `"why did you..."` question as a top-priority blind spot so the user never corrects twice.
3. **Shift-Left & Structure Over Exhortation:** Fix the earliest upstream brief/template/table row that allowed a defect rather than downstream `"remember to..."` prose; recommend a script/hook when deterministic code beats prompt text.
4. **Subtraction (*Via Negativa*) & Zero Redundant Discovery:** Delete waves, syncs, or rules that cost turns without catching defects, and eliminate `>=2` agents redundantly probing the same runtime/repo fact.
5. **Mine Positive Outliers (`ECE < 0.5` with `PASS`):** Capture winning shortcuts and native tool tactics from fast, clean runs—not only failures.

## 4. Five Evolutionary Anti-Bloat & Hill-Climbing Laws
1. **Hard Line-Cap Conservation (`wc -l` verified):** `SKILL.md<=50`, `playbooks/*.md<=45`, `personas/*.md<=30`, `wow-baselines.md<=40`. Compress, generalize, or prune weaker lines to add new ones—sharpen, never bloat.
2. **Domain-Generality Routing:** Orchestration/persona/estimation fixes -> `way-of-work/`; reusable domain craft -> sibling skills (e.g., `coding-lessons`, `verify-loop`); zero repo-specific leaks. Update `README.md` only if files/roles/metrics structurally change.
3. **Damped Priors (`n=1` Guard):** Smooth numeric `wow-baselines.md` updates via `0.7 * old + 0.3 * obs` (skip latency inflation on overlapping container runs).
4. **Hypothesis Changelog & Rollback:** Append 1 JSON line via `>>` to `calibration/wow-run-history.jsonl` (`ts_start`, `ts_end`, `container`, `sid`, `domain`, `tier`, `est_s`, `act_s`, `e2e_ratio`, `ftr`, `fpr`, `scr`, `cdo`, `surprise`, `skill_mutation`, `expected_effect`). Revert mutations that hurt metrics across `>=2` subsequent runs.
5. **3-Line Final Report Footer:** End user report with `E2E Forecast vs Actual`, `6-Metric Summary`, and `Skill Evolution Persisted`.
