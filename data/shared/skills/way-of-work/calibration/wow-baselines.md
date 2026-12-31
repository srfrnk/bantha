<!-- way-of-work skill set | kind: calibration baselines | human docs: ../README.md -->
# Empirical Estimation & Flow Baselines (Hard Cap: <=40 Lines)

Parsed automatically by `wow` MCP (`wow_init`, `wow_plan_dag`, `wow_retro_report`, `wow_closeout`) for all turn/time sizing, contention scaling, E2E buffering, and damped (`0.7*old + 0.3*obs`) closeout updates—agents never compute these formulas by hand.

## Model & Concurrency Priors
- `sec_per_turn_baseline`: `30.02` (calibrate toward observed median across healthy nodes)
- `parallel_contention_alpha`: `0.25` -> `contention_factor(K) = 1.0 + 0.25 * (K - 1)`
- `max_parallel_k_readonly`: `3` (3 workers + 1 Manager fit `[ncx]` 6144 MiB RAM cache without eviction thrashing)
- `max_parallel_k_heavy`: `2` (executors/verifiers running compilers, test suites, or large memory workloads in 16 GB container)
- `oversize_node_ceiling`: `max_turns = 12` or `solo_est_s = 180` (any node above 12 turns / 3 min -> `SPLIT_REQUIRED` before dispatch)
- `short_checkin_timer_s`: `60–90` (Wave 0 analysis/scout/scrum/qa), `120–180` (micro-exec/integrator); never arm blind `600s` timers—extend `+60–90s` only if healthy progress.

## End-to-End (E2E) Forecast Buffers
`E2E_EST_WALL_S = round(sum_critical_path_wave_s * tier_e2e_buffer)`
- `tier1_e2e_buffer`: `1.15` (compact 2–3 node DAG, direct peer handoffs)
- `tier2_e2e_buffer`: `1.30` (includes `scrum-master` syncs + independent verification)
- `tier3_e2e_buffer`: `1.45` (includes pre-execution `peer-critic`, `integrator`, and closeout evolution)

## Role Default Baselines (Tier-1 Fast Lookup & Cold-Start Reference)
| Persona Role | Base Turns | Solo Est (s) | Typical Check Overhead (s) |
| :--- | :--- | :--- | :--- |
| `wow-plan-context-scout` | `5` | `75` | `0` |
| `wow-plan-deep-researcher` | `8` | `130` | `15` |
| `wow-plan-solution-planner` / `dag-decomposer` | `6` | `95` | `0` |
| `wow-plan-flow-estimator` | `5` | `75` | `10` |
| `wow-exec-stage-executor` | `10` | `160` | `30` |
| `wow-exec-scrum-master` | `5` | `75` | `0` |
| `wow-exec-integrator` | `8` | `140` | `30` |
| `wow-qa-stage-verifier` / `peer-critic` | `6` | `110` | `30` |
| `wow-fix-blocker-solver` / `pivot-strategist` | `8` | `135` | `20` |
| `wow-evo-auditor` / `learning-curator` | `6` | `95` | `10` |

## Active Validated Heuristics (Max 5 — Replace Weakest When Full)
1. Always scout unconfirmed paths/interfaces before locking multi-wave write scopes (reduces `SCR` & `FTR` misses).
2. Cap build/test-running parallel waves at `K<=2` in 16 GB containers to prevent OOM and GPU queue thrash.
3. Never run project `view`/`git diff`/probes in Manager chat after `agent_dispatch`; end turn immediately for reactive wakeup.
4. Prefer short 1–3 min fail-fast timers (`60–180s`); grant `+60–90s` only on confirmed progress, else pivot or split narrower.
5. Never reuse subagents across waves via `agent_send` (creates 180k+ KV threads); always dispatch fresh bounded nodes.
