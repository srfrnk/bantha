<!-- way-of-work skill set | kind: manager playbook (phase 01) | human docs: ../README.md -->
# Phase 01: Right-Sizing, Discovery & Solution Planning (<=45 Lines)

## 1. Team Right-Sizing Matrix (Protect Effectiveness & `CDO`)
Personas are composable roles, never mandatory bureaucracy. Match tier to structural risk:
| Tier | Task Signature | Required Workflow Path |
| :--- | :--- | :--- |
| **T1 Compact** | 2–3 micro-nodes, low blast radius | Wave-0 `context-scout` (`<=75s`) -> `stage-executor` -> `stage-verifier` (rolling `wow-02`). |
| **T2 Standard** | 3–6 nodes, moderate unknowns, or parallel branches | Wave-0 Discovery -> (`scrum-master` if `>=2`) -> `dag-decomposer` (+ `flow-estimator`) -> Waves -> Evo closeout. |
| **T3 High-Stakes** | 6+ nodes, major design trade-offs, wide blast radius | Wave-0 Discovery -> `scrum-master` -> `solution-planner` -> `peer-critic` -> `dag-decomposer` -> `peer-critic` -> Waves -> Evo closeout. |

## 2. Start Slow: Wave 0 Micro-Analysis (`60–90s`, `4–6` Turns) Before Big Plans
Never invent a grand 6-wave plan blind on turn 1. Always start with **one short, tightly bounded `60–90s` (`4–6` turn) analysis/scout wave** (`wow-plan-context-scout.md` / `wow-plan-deep-researcher.md`) to map actual files, scope size, and available tools—then expand the DAG incrementally on a **rolling horizon**. On T3, have `wow-qa-peer-critic.md` challenge `wow-plan-solution-planner.md` before decomposing execution waves.

## 3. Specialist Persona Catalog (`<skill_dir>/personas/<file>.md`)
Managers **never** `view` persona cards during normal runs—pass the card path to the subagent so only that subagent loads it:
| Squad | Persona File | Access | When Manager Dispatches It |
| :--- | :--- | :--- | :--- |
| **Plan** | `wow-plan-context-scout.md` | Read-only | Fast structural map of local files, symbols/sections, conventions, blast radius. |
| **Plan** | `wow-plan-deep-researcher.md` | Read + `/tmp` probe | Open domain questions, external docs/sources, throwaway capability probes. |
| **Plan** | `wow-plan-solution-planner.md` | Read-only | Target architecture/methodology, option trade-offs, cross-branch contracts. |
| **Plan** | `wow-plan-dag-decomposer.md` | Read-only | Slices chosen approach into parallel waves, disjoint scopes, & scrum sync gates. |
| **Plan** | `wow-plan-flow-estimator.md` | Read-only | Inspects unmeasured artifact sizes/checks to give structural `reads/edits/checks/heavy` inputs for `wow_plan_dag`. |
| **Exec** | `wow-exec-stage-executor.md` | Scoped write | Executes 1 bounded production node strictly inside allowed scope + node checks. |
| **Exec** | `wow-exec-scrum-master.md` | `/tmp` bus write | Wave standup: reconciles `[FOR: ...]` peer contracts & flags conflicts into `sync/*-scrum.md`. |
| **Exec** | `wow-exec-integrator.md` | Scoped seam write | Wires/harmonizes parallel branch outputs across seams using latest scrum brief. |
| **QA** | `wow-qa-stage-verifier.md` | Read + check run | Deterministic verification against `DONE_CHECK`, scope bounds, & domain matrix. |
| **QA** | `wow-qa-peer-critic.md` | Read-only | Adversarial red-team of another agent's plan, DAG, assumptions, or blind spots. |
| **Fix** | `wow-fix-blocker-solver.md` | Read / scoped probe | Root-cause diagnosis & surgical fix for a concrete error or edit-hook block. |
| **Fix** | `wow-fix-pivot-strategist.md` | Read + `/tmp` probe | Abandons timed-out/dead approach; proposes 2–3 orthogonal directions or splits. |
| **Evo** | `wow-evo-auditor.md` | Read-only | Reviews `wow_retro_report` (E2E + 9 metrics + history); prescribes mutations. |
| **Evo** | `wow-evo-learning-curator.md` | `<skill_dir>` write | Persists closeout baselines, `wow-run-history.jsonl`, & surgical skill edits. |

**Mandatory Next Step:** Before your first `agent_dispatch`, `view` `<skill_dir>/playbooks/wow-02-build-dag.md` and `<skill_dir>/playbooks/wow-03-dispatch-wave.md` so the `/tmp` bus, `ledger.md`, timers, persona cards, and receipt caps are wired from Wave 1.
