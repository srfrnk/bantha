<!-- way-of-work skill set | kind: calibration baselines | human docs: ../README.md -->
# Empirical Estimation & Flow Baselines (Hard Cap: <=40 Lines)

Updated once at session closeout by `wow-evo-learning-curator` using damped smoothing: `new = round(0.7 * old + 0.3 * observed, 2)`. Skip updating latency priors when `wow-run-history.jsonl` shows overlapping multi-container runs causing host GPU contention spikes.

## Model & Concurrency Priors
- `sec_per_turn_baseline`: `14.0` (calibrate toward observed median across healthy nodes)
- `parallel_contention_alpha`: `0.25` -> `contention_factor(K) = 1.0 + 0.25 * (K - 1)`
- `max_parallel_k_readonly`: `uncapped` (batch all ready read-only nodes in 1 wave; throttle only if `ECE > 1.4`)
- `max_parallel_k_heavy`: `2` (executors/verifiers running compilers, test suites, or large memory workloads in 16 GB container)
- `oversize_node_ceiling`: `max_turns = 15` or `solo_est_s = 240` (any node above ceiling -> `SPLIT_REQUIRED` before dispatch)
- `short_checkin_timer_s`: `60–120` (recon/scout/plan/scrum/qa), `120–240` (exec/integrator); never arm blind `600s` timers—extend `+60–120s` only if healthy progress.

## End-to-End (E2E) Forecast Buffers
`E2E_EST_WALL_S = round(sum_critical_path_wave_s * tier_e2e_buffer)`
- `tier1_e2e_buffer`: `1.15` (compact 2–3 node DAG, direct peer handoffs)
- `tier2_e2e_buffer`: `1.30` (includes `scrum-master` syncs + independent verification)
- `tier3_e2e_buffer`: `1.45` (includes pre-execution `peer-critic`, `integrator`, and closeout evolution)

## Role Default Baselines (Tier-1 Fast Lookup & Cold-Start Reference)
| Persona Role | Base Turns | Solo Est (s) | Typical Check Overhead (s) |
| :--- | :--- | :--- | :--- |
| `wow-plan-context-scout` | `6` | `90` | `0` |
| `wow-plan-deep-researcher` | `10` | `160` | `20` |
| `wow-plan-solution-planner` / `dag-decomposer` | `8` | `120` | `0` |
| `wow-plan-flow-estimator` | `6` | `90` | `10` |
| `wow-exec-stage-executor` | `12` | `210` | `45` |
| `wow-exec-scrum-master` | `6` | `90` | `0` |
| `wow-exec-integrator` | `10` | `180` | `45` |
| `wow-qa-stage-verifier` / `peer-critic` | `8` | `140` | `45` |
| `wow-fix-blocker-solver` / `pivot-strategist` | `10` | `170` | `30` |
| `wow-evo-auditor` / `learning-curator` | `7` | `110` | `10` |

## Active Validated Heuristics (Max 5 — Replace Weakest When Full)
1. Always scout unconfirmed paths/interfaces before locking multi-wave write scopes (reduces `SCR` & `FTR` misses).
2. Cap build/test-running parallel waves at `K<=2` in 16 GB containers to prevent OOM and GPU queue thrash.
3. Never run project `view`/`git diff`/probes in Manager chat after `agent_dispatch`; end turn immediately for reactive wakeup.
4. Prefer short 1–4 min fail-fast timers; grant `+60–120s` only on confirmed progress, else pivot or spawn narrower follow-up.
