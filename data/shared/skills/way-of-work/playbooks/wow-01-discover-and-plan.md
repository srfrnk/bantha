<!-- way-of-work skill set | kind: manager playbook (phase 01) | human docs: ../README.md -->
# Phase 01: Right-Sizing, Discovery & Solution Planning (<=45 Lines)

## 1. Team Right-Sizing Matrix (Protect Effectiveness & `CDO`)
Personas are composable roles, never mandatory bureaucracy. Match tier to structural risk:
| Tier | Task Signature | Required Workflow Path |
| :--- | :--- | :--- |
| **T1 Compact** | 2–3 clear nodes, known paths/sources, low blast radius | Skip Phase 01 subagents -> build DAG (`wow-02`), run `stage-executor`(s), gate with `stage-verifier`. |
| **T2 Standard** | 3–6 nodes, moderate unknowns, or parallel branches | Parallel Discovery -> (`scrum-master` if `>=2`) -> `dag-decomposer` + `flow-estimator` -> Execution/Sync/Verify -> Evo closeout. |
| **T3 High-Stakes** | 6+ nodes, major design trade-offs, wide blast radius | Parallel Discovery -> `scrum-master` -> `solution-planner` -> `peer-critic` -> `dag-decomposer` + `flow-estimator` -> `peer-critic` -> Waves -> Evo closeout. |

## 2. Discovery-Before-Planning Rule
Never build a multi-wave DAG blind. Whenever file paths, symbols, schemas, external docs, or tool capabilities are unconfirmed, dispatch parallel read-only `wow-plan-context-scout` and/or `wow-plan-deep-researcher` agents first (following `wow-03` packet briefs). On T3, have `wow-qa-peer-critic` challenge `wow-plan-solution-planner`'s packet before decomposing into waves.

## 3. Specialist Persona Catalog (`<skill_dir>/personas/<file>.md`)
Managers **never** `view` persona cards during normal runs—pass the card path to the subagent so only that subagent loads it:
| Squad | Persona File | Access | When Manager Dispatches It |
| :--- | :--- | :--- | :--- |
| **Plan** | `wow-plan-context-scout.md` | Read-only | Fast structural map of local files, symbols/sections, conventions, blast radius. |
| **Plan** | `wow-plan-deep-researcher.md` | Read + `/tmp` probe | Open domain questions, external docs/sources, throwaway capability probes. |
| **Plan** | `wow-plan-solution-planner.md` | Read-only | Target architecture/methodology, option trade-offs, cross-branch contracts. |
| **Plan** | `wow-plan-dag-decomposer.md` | Read-only | Slices chosen approach into parallel waves, disjoint scopes, & scrum sync gates. |
| **Plan** | `wow-plan-flow-estimator.md` | Read-only | Reads `wow-baselines.md`; forecasts E2E + node turns, wave timers, & safe `K`. |
| **Exec** | `wow-exec-stage-executor.md` | Scoped write | Executes 1 bounded production node strictly inside allowed scope + node checks. |
| **Exec** | `wow-exec-scrum-master.md` | `/tmp` bus write | Wave standup: reconciles peer packets, catches conflicts, updates metrics/timers. |
| **Exec** | `wow-exec-integrator.md` | Scoped seam write | Wires/harmonizes parallel branch outputs across seams using latest scrum brief. |
| **QA** | `wow-qa-stage-verifier.md` | Read + check run | Deterministic verification against `DONE_CHECK`, scope bounds, & domain matrix. |
| **QA** | `wow-qa-peer-critic.md` | Read-only | Adversarial red-team of another agent's plan, DAG, assumptions, or blind spots. |
| **Fix** | `wow-fix-blocker-solver.md` | Read / scoped probe | Root-cause diagnosis & surgical fix for a concrete error or edit-hook block. |
| **Fix** | `wow-fix-pivot-strategist.md` | Read + `/tmp` probe | Abandons timed-out/dead approach; proposes 2–3 orthogonal directions or splits. |
| **Evo** | `wow-evo-auditor.md` | Read-only | Reviews E2E forecast vs actuals + 6 metrics + run history; proposes mutations. |
| **Evo** | `wow-evo-learning-curator.md` | `<skill_dir>` write | Persists closeout baselines, `wow-run-history.jsonl`, & surgical skill edits. |

**Mandatory Next Step:** Before your first `agent_dispatch`, `view` `<skill_dir>/playbooks/wow-02-build-dag.md` and `<skill_dir>/playbooks/wow-03-dispatch-wave.md` so the `/tmp` bus, `ledger.md`, timers, persona cards, and receipt caps are wired from Wave 1.
