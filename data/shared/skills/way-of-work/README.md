# `way-of-work` — Recursively Improving Agent Team Operating Model

> **For Humans Only:** This `README.md` documents the entire `way-of-work` skill suite for human operators and engineers. Agents are explicitly instructed in [`SKILL.md`](./SKILL.md) **never** to load `README.md` during task execution so it carries **zero runtime token cost**.

---

## 1. Why `way-of-work` Exists

Autonomous agents fail on non-trivial tasks in predictable ways:
1. **Scope creep & big-bang edits:** Trying to solve multiple stages or "helpfully" rewrite adjacent artifacts at once.
2. **Tunnel-vision loops:** Grinding for 20 minutes on a broken approach instead of changing direction.
3. **Sequential bottlenecks:** Running independent work serially instead of modelling the true dependency graph (DAG).
4. **Manager context bloat & telephone-game loss:** Passing raw logs and technical details through the main agent's chat window until context compression erases the plan.
5. **Static repetition across sessions:** Making the exact same estimation, decomposition, or tooling mistakes in Session 20 as in Session 1.

**`way-of-work`** replaces ad-hoc linear execution with a **domain-agnostic, DAG-driven, recursively self-improving team operating model** tailored for **Crush** across multiple model sizes (from local quantized 27B models up to frontier cloud models) and across **any domain**—software engineering, research, quantitative analysis, technical writing, strategy, and operations.

Its goal is **not** to start as a static "perfect" prompt, but to **measure its own performance and recursively sharpen its playbooks, personas, and estimation priors session after session**.

---

## 2. Suite Structure & `wow-*` Naming Convention

Only [`SKILL.md`](./SKILL.md) registers in Crush's top-level skill catalog (1 system-prompt entry). Every sub-skill lives inside `playbooks/`, `personas/`, or `calibration/` and uses a **`wow-` prefix + lifecycle phase (`01..06`) or squad tag (`plan`, `exec`, `qa`, `fix`, `evo`)** so files are immediately recognizable in file trees, editor tabs, `git diff`, and fuzzy search:

```text
data/shared/skills/way-of-work/                  # Mounted rw in Crush at /home/sandbox/.shared/skills/way-of-work/
├── README.md                                    # Human-only architectural guide (never loaded by agents at runtime)
├── SKILL.md                                     # <=50L: Aggressive auto-trigger, Gate 0 fast-exit, Manager mandate, router
├── playbooks/                                   # <=45L each: Manager phase sub-skills (loaded lazily via `view`)
│   ├── wow-01-discover-and-plan.md              # Phase 01: Tier 1-3 right-sizing, discovery scouts, solution planning
│   ├── wow-02-build-dag.md                      # Phase 02: /tmp bus init, E2E forecast, parallel DAG & disjoint-write proof
│   ├── wow-03-dispatch-wave.md                  # Phase 03: Batched Crush `agent` waves, `todos` sync, timers, wire formats
│   ├── wow-04-verify-and-integrate.md           # Phase 04: `scrum-master` standup, `integrator` fan-in, 5-domain matrix
│   ├── wow-05-unblock-and-resume.md             # Phase 05: Contention vs stall circuit breakers, Solver/Pivot, auto-resume
│   └── wow-06-critique-and-learn.md             # Phase 06: 6 wave control metrics, E2E review, recursive skill mutation
├── personas/                                    # <=30L each: Subagent role cards (`view`ed ONLY by the assigned subagent)
│   ├── wow-plan-context-scout.md                # [Plan Squad] Fast local structural inventory & blast-radius mapper
│   ├── wow-plan-deep-researcher.md              # [Plan Squad] Open-question investigator & throwaway capability prober
│   ├── wow-plan-solution-planner.md             # [Plan Squad] Target approach, trade-offs, & cross-branch seam contracts
│   ├── wow-plan-dag-decomposer.md               # [Plan Squad] Slices approach into maximally parallel waves + scrum gates
│   ├── wow-plan-flow-estimator.md               # [Plan Squad] Empirical E2E forecast, node turn budgets, wave timers & K
│   ├── wow-exec-stage-executor.md               # [Exec Squad] Executes 1 bounded node strictly inside allowed scope
│   ├── wow-exec-scrum-master.md                 # [Exec Squad] Facilitates wave standup, catches peer conflicts, rolls up metrics
│   ├── wow-exec-integrator.md                   # [Exec Squad] Wires/harmonizes parallel outputs across shared seams
│   ├── wow-qa-stage-verifier.md                 # [QA Squad]   Deterministic gatekeeper enforcing `DONE_CHECK` & `FPR=0`
│   ├── wow-qa-peer-critic.md                    # [QA Squad]   Adversarial red-teamer challenging plans, DAGs, or blind spots
│   ├── wow-fix-blocker-solver.md                # [Fix Squad]  Root-cause surgeon resolving concrete errors or hook blocks
│   ├── wow-fix-pivot-strategist.md              # [Fix Squad]  Closes dead-end paths; proposes 2-3 orthogonal directions
│   ├── wow-evo-auditor.md                       # [Evo Squad]  Scores E2E forecast vs actuals + run history; prescribes edits
│   └── wow-evo-learning-curator.md              # [Evo Squad]  Persists damped baselines, run history, & surgical skill edits
└── calibration/                                 # Cross-session empirical memory (written ONCE at Phase 06 closeout)
    ├── wow-baselines.md                         # <=40L: Living turn-speed, contention(K), & E2E buffer priors
    └── wow-run-history.jsonl                    # Append-only 1-JSON-line/session scorecard & mutation changelog
```

---

## 3. End-to-End Operating Lifecycle

### Aggressive Auto-Trigger + Cheap Gate 0 Fast-Exit
`SKILL.md` instructs the agent to load `way-of-work` on **any potentially non-trivial goal across any domain**—activating and taking its 10-second **Gate 0 Fast-Exit** (~450 tokens) is strictly preferred over skipping it because complexity was underestimated.

If **Gate 0** detects multi-part deliverables, unverified unknowns, multi-check/high-risk mutations, or parallelism/critique upside, the main agent enters **Manager Mode**:

```mermaid
flowchart TD
    REQ["User Goal (Any Domain)"] --> G0{"Gate 0: Structural Triage"}
    G0 -- "Trivial (All 4 Checks = No)" --> DIRECT["Fast-Exit: Solve Directly (0 Subagents, 0 /tmp Files)"]
    G0 -- "Non-Trivial" --> P1["Playbook 01: Right-Size Tier (T1 / T2 / T3) & Run Parallel Scouts"]
    P1 --> P2["Playbook 02: Init /tmp/wow-<sid8>-<goal>/ Bus, Forecast E2E, Build Parallel DAG"]
    P2 --> P3["Playbook 03: Arm Wave Timer & Batch Parallel Crush `agent` Calls"]
    P3 --> DONE_W{"Wave Returned"}
    DONE_W -- "Stall / BLOCKED / 2x Fail" --> P5["Playbook 05: Solver or Pivot -> Drain Independent DAG -> Single-Ask / Auto-Resume"]
    P5 --> P3
    DONE_W -- ">=2 Parallel Nodes or Flags" --> SCRUM["Playbook 04: `wow-exec-scrum-master` Standup Sync + Timer Recalibration"]
    DONE_W -- "1->1 Clean Edge" --> VER["Playbook 04: `integrator` (if fan-in) + `stage-verifier` / `peer-critic`"]
    SCRUM --> VER
    VER -- "More Waves Remain" --> P3
    VER -- "All Waves Verified" --> P6["Playbook 06: E2E Review -> `auditor` -> `learning-curator` (Single Shared Write)"]
```

### Right-Sizing Tiers (Protecting Effectiveness & Avoiding Bureaucracy)
The 14 personas are **composable roles, not mandatory headcount**:
- **Tier 1 (Compact — 2–3 clear nodes, low risk):** Manager sketches the DAG directly using `wow-baselines.md` -> `stage-executor`(s) -> `stage-verifier`. (`scrum-master` skipped on `1 -> 1` edges; Phase 06 runs only if estimates/metrics drifted.)
- **Tier 2 (Standard — 3–6 nodes, unknowns, or parallel branches):** Parallel `context-scout`/`deep-researcher` -> `dag-decomposer` + `flow-estimator` -> parallel `stage-executor` waves -> `scrum-master` (+ `integrator`) -> `stage-verifier` -> Phase 06 closeout.
- **Tier 3 (High-Stakes — 6+ nodes, major trade-offs, wide blast radius):** Adds `solution-planner` challenged by `peer-critic` *before* decomposition, `peer-critic` on the DAG *before* execution, and `peer-critic` alongside final verification.

---

## 4. Out-of-Band Peer Context Bus (`/tmp/wow-<sid8>-<goal-slug>/`)

To keep the Manager's context window near **$O(1)$ per wave** (~70 tokens per node) while giving peers lossless technical detail, subagents never pass heavy technical findings through Manager chat:

```mermaid
flowchart LR
    M["Manager Chat Context (<=6-Line Receipts Only)"]
    subgraph W1["Parallel Wave 1"]
        A["N1a (stage-executor)"]
        B["N1b (stage-executor)"]
    end
    subgraph BUS["Container-Local /tmp/wow-<sid8>-<goal>/"]
        PA["handoffs/w1-N1a-stage-executor.md (<=80L)"]
        PB["handoffs/w1-N1b-stage-executor.md (<=80L)"]
        SM_DOC["sync/w1-scrum.md (<=60L)"]
        LED["ledger.md (<=35L)"]
    end
    SM["wow-exec-scrum-master"]
    NEXT["Wave 2 Subagents"]

    M -- "12L Brief + File Pointers" --> A & B
    A --> PA
    B --> PB
    A & B -- "<=6L Receipt" --> M
    M -- "Trigger Standup" --> SM
    PA & PB & LED --> SM
    SM --> SM_DOC & LED
    SM -- "<=8L Standup Pulse" --> M
    M -- "READ_PACKETS: sync/w1-scrum.md" --> NEXT
    SM_DOC --> NEXT
```

1. **Manager Chat Receipts (`<=6` lines):** Status, turn/time telemetry, 1-sentence summary, 1-line check result, packet path, and flags.
2. **Peer Handoff Packets (`handoffs/*.md`, `<=80` lines):** Exact `file:line` pins/citations, changes, verification outputs, `[FOR: <role/topic>]` peer contracts, and `SKILL_FEEDBACK`. Heavy stdout (`>20` lines) goes to `raw/*.log` (queried selectively, never read wholesale).
3. **Scrum Standup Sync (`sync/<wave>-scrum.md`, `<=60` lines):** `wow-exec-scrum-master` reconciles parallel packets, catches **incompatible assumptions made simultaneously by parallel peers** (e.g., mismatched units or schemas), prunes any `>80`-line packet, updates wave metrics & timers, and gives downstream waves **1** unified file to read instead of $N \times M$ packets.

---

## 5. Smart Estimation & Two-Level Control Metrics

### Pre-Flight Estimation & Dual Circuit Breakers
- **Outer Timer (`timer` MCP):** `wow-plan-flow-estimator` computes wave timers from real artifact sizes (`wc -l`), check costs, `wow-baselines.md` turn speed, and parallel contention (`1 + alpha*(K-1)`), capping `K<=2` on memory/build-heavy waves in 16 GB containers and rejecting any node `>20` turns or `>480s` solo work (`SPLIT_REQUIRED`) *before* dispatch.
- **Inner Self-Stop (Persona Card):** Every persona embeds a hard `max_turns` + `2`-same-error retry ceiling so synchronous Crush `agent` calls self-terminate cleanly without looping.

### Level A — End-to-End (E2E) Session Forecast vs. Actuals
Locked in `ledger.md` before Wave 1 (`est_wall_s`, `est_waves`, `est_runs`, `risk_hypothesis`) and audited at completion (`E2E_TIME_RATIO`, `E2E_WAVE_DRIFT`, `E2E_REWORK_SHARE`, `E2E_HYPOTHESIS_HIT`) so the team learns what surprised it and calibrates future whole-task predictions.

### Level B — Six Live Wave Control Metrics (Goodhart-Resistant Pairs)
| Metric | Objective Owned | Healthy Band | Automatic Mid-Run Manager Intervention |
| :--- | :--- | :--- | :--- |
| **`FTR`** *(First-Time-Right)* | Effectiveness | `>= 0.80` | `<0.75` or 2 `PARTIAL`/`BLOCKED` -> shrink remaining node scopes 2x & scout unmapped inputs. |
| **`FPR`** *(False-Pass Escape)* | Correctness | **`0`** | `>0` -> Trust Downgrade: forbid self-certified waves; require `stage-verifier` + `peer-critic`. |
| **`SCR`** *(Seam Conflict Rate)* | Quality & Teamwork | `0` | `>=1` -> freeze dependent fan-out until `scrum-master` pins shared contract in `sync/<wave>-scrum.md`. |
| **`ECE`** *(Wave Timer Ratio)* | Delivery Time & Flow | `0.50 – 1.30` | `>1.4` uniform across healthy siblings -> shared host GPU contention (scale timers, drop `K`); lone outlier ceiling -> trip Phase 05 pivot. |
| **`CDO`** *(Coord. Overhead)* | Anti-Bureaucracy | `<=0.35` (`0.45` T3) | Above cap while `FTR == 1.0` -> skip optional `1->1` syncs & merge trivial single-owner steps. |
| **`CHS`** *(Context Hygiene)* | Context Efficiency | **`100%`** | `<100%` -> `scrum-master` prunes bloated packet before downstream reads; tighten brief cap. |

---

## 6. Unblocking, Drain-Before-Ask & Auto-Resume (Playbook 05)

When an approach stalls, the Manager never says *"try harder on the same path"*:
1. **Fresh-Context Recovery:** Point `wow-fix-blocker-solver` (for concrete errors/edit-hook blocks) or `wow-fix-pivot-strategist` (for timeouts/dead-end directions) directly at the stalled node's `/tmp` packet.
2. **Drain Independent DAG Branches First:** Complete every non-blocked wave/branch before interrupting the user.
3. **Single-Ask & Auto-Resume:** Auto-resolve low-divergence reversible defaults (logging them in `ledger.md`). Ask the user *only* on true hard gates (permissions/network, secrets, irreversible actions, high-divergence product choices) in one consolidated prompt—and **auto-resume all remaining waves to completion** as soon as they answer.

---

## 7. Recursive Self-Improvement & Multi-Container Safety

### How the Skill Suite Improves Session Over Session
1. **Distributed `SKILL_FEEDBACK`:** Every subagent reports flaws in its own persona card, brief, or estimate at the bottom of its `/tmp` handoff packet.
2. **End-of-Session Audit (`wow-evo-auditor`):** Compares E2E Forecast vs. Actuals, reviews `SKILL_FEEDBACK`, and inspects `tail -n 10 calibration/wow-run-history.jsonl` to check whether recent `skill_mutation`s improved or hurt metrics (prescribing an explicit **rollback** if a prior mutation degraded `FTR`, `CDO`, or `e2e_ratio` over `>=2` runs).
3. **Disciplined Mutation (`wow-evo-learning-curator` — 5 Anti-Bloat Laws):**
   - **Hard Line Caps (`wc -l` enforced):** `SKILL.md <= 50L`, `playbooks/*.md <= 45L`, `personas/*.md <= 30L`, `wow-baselines.md <= 40L`. Adding a rule at capacity requires compressing, generalizing, or pruning weaker lines—skills grow *denser and sharper*, never bloated.
   - **Domain Purity:** Orchestration/estimation/persona lessons stay in `way-of-work/`; reusable domain craft routes to sibling skills (e.g., `coding-lessons`, `verify-loop`); repo-specific quirks are never hardcoded.
   - **Damped Calibration:** `new = 0.7 * old + 0.3 * obs` prevents single-run outliers from swinging timers.

### Concurrent Bantha Container Safety
- **100% isolated mid-run state:** Concurrent Bantha containers run in separate project directories (separate `.crush/` DB & timers) and separate container-private `/tmp/wow-<sid8>-<goal>/` buses—**zero** writes to the shared skill folder occur mid-run.
- **Single end-of-session closeout write:** `wow-run-history.jsonl` uses single-line POSIX `>>` (`O_APPEND`, atomic under 4 KB) stamped with `"container"` (`$HOSTNAME`), `ts_start`, and `ts_end`; `.md` refinements perform a fresh `view` immediately before targeted `edit`.

### Inspecting Learnings as a Human
- View recent session telemetry & mutations: `tail -n 20 data/shared/skills/way-of-work/calibration/wow-run-history.jsonl`
- Audit exact self-improvements made by the team: `git diff data/shared/skills/way-of-work/`
