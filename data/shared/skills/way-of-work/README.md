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

## 2. Founding Goals & Constitutional Design Principles (Long-Term North Star)

> **Why this section exists (Anti-Divergence Memory):** Future human edits and autonomous `wow-evo-*` self-improvements must preserve these nine founding principles discovered during design and live Bantha field testing. Evolve tactics and tighten baselines, **never** erode these invariants:

1. **Always Trigger, Fast-Exit Cheaply (Never Miss Complexity):**
   Auto-trigger `way-of-work` by default on *any* potentially non-trivial goal across *any* domain. Paying ~450 tokens to take Gate 0's 10-second fast-exit on a simple task is strictly better than missing orchestration because an agent underestimated complexity.
2. **Domain-Agnostic Ways of Work (Not a Rigid Linear Coding Checklist):**
   Treat software, research, quantitative analysis, writing, strategy, design, and operations with equal deterministic rigor—adapting team shape and verification rubrics to the goal rather than following a fixed linear procedure.
3. **Start Slow & Small, Fail Fast, Brutal Micro-Scoping (Rolling Horizon):**
   - **Never big-bang plan upfront (`W0S = 1`):** Always open with one tiny `60–90s` (`4–6` turn) recon/analysis wave to establish ground truth, then expand the DAG on a **rolling horizon** as facts are proven.
   - **Brutal micro-scoping (`MSS >= 80%`):** Keep every node to **1–3 minutes (`<=12` turns / `<=180s`)** targeting **1 narrow question or 1 file/symbol cluster**—if a stage title joins two components with `"and"`, split it.
   - **Short check-in timers & rapid pivots (`FFV <= 120s`):** Use `60–90s` (recon/plan/qa) and `120–180s` (exec) timers (with optional `15–30s` delegated progress checks). Extend `+60–90s` *only* on verified forward progress; otherwise pivot or split immediately instead of burning 10 minutes.
4. **Manager Role = End-to-End Owner, Ruthless Delegator & User Comms Owner:**
   - The Manager owns end-to-end outcome success across four objectives (**Correctness, Quality, Effectiveness, Delivery Time**), owns all user communication, and owns team learning—never touching project files, running `bash`/`git diff` probes, or manually synthesizing multi-agent findings.
   - Keep user-facing `todos` meaningful and task-specific (no internal DAG IDs like `W2A-3` or vague phase labels), with human durations (`2m37s`), front-loaded `[est ~...]` on active/pending items, and a final `Completion [Est | Rem]` tracker. After `agent_dispatch`, emit `waiting_phrase` and **end the turn immediately**.
5. **Progressive Disclosure & Multi-Model / KV-Cache Harmony:**
   - Support Crush across local quantized/MoE models (e.g., Strata on a single 24 GB GPU) and frontier cloud models via tiny single-phase playbooks (`<=45L`) and standalone `wow-<squad>-*` persona cards (`<=30L`) loaded *only* by the agent that needs them.
   - Align wave concurrency (`K=4` read-only / `K=2` heavy build-or-test in 16 GB containers) with Strata's `parallel` KV slots so concurrent subagents reuse hot/parked KV caches instead of thrashing VRAM or OOM-killing the container.
6. **Out-of-Band Peer Context Bus (`/tmp/wow-<sid8>-<goal>/`) & Scrum Standup Syncs:**
   - Keep Manager chat context near **$O(1)$ per wave** (`<=6`-line receipts only).
   - Subagents exchange rich technical findings peer-to-peer via `/tmp` packets (`<=80L`; heavy stdout in `raw/*.log`). At `>=2`-agent fan-in points, `wow-exec-scrum-master` runs a Scrum standup (`sync/*-scrum.md <=60L`) to catch incompatible parallel assumptions early and collapse $N \times M$ downstream reads into `1`.
7. **Deterministic Code (`wow` MCP) vs. Qualitative LLM Judgment (Zero LLM State-Keeping):**
   - **Never ask an LLM in prose to do what deterministic code does reliably:** all deterministic logic and state memory MUST live in `data/shared/mcp/wow-mcp.py` (backed by container-local state files, never LLM context memory)—including immutable todo/history state, windowed `todos` rendering, live-agent / `agent_send` tracking, wall-clock timing, DAG cycle/write-scope validation, wave ordering, canonical dispatch prompt/path rendering, partial-wave wakeup tracking, 9-metric calculation, counterfactual min-wave replay, damped `0.7/0.3` baseline smoothing, and 24-file line-cap checks.
   - Markdown playbooks and personas hold **only qualitative judgment** (triage, architecture, decomposition boundaries, domain execution, semantic conflict detection, red-teaming, root-cause/pivot reasoning, and authoring sharper rules).
8. **Autonomous Unblocking, Zero Dropped `PARTIAL`s, Drain-Before-Ask & Auto-Resume:**
   - Separate inward root-cause surgery (`wow-fix-blocker-solver`) from outward lateral reframing (`wow-fix-pivot-strategist`).
   - Every `PARTIAL` remainder must receive an explicit disposition (narrow follow-up node, recovery, or explicit external gap—never silently dropped).
   - Drain all independent runnable DAG branches *before* interrupting the user, auto-decide reversible defaults, ask hard user gates once concisely, and **auto-resume** all remaining waves to a single consolidated report.
9. **Recursive Cross-Session Self-Improvement Without Bloat or Shared-State Races:**
   - Every persona acts as a sensor (`SKILL_FEEDBACK`), and mid-run user nudges/questions are treated as **P0 `USER_SIGNALS`** so the user never has to correct the same behavior twice.
   - `wow-evo-auditor` critiques counterfactual parallelism, estimation quality, shift-left root causes, structure-over-prose opportunities, subtraction of non-value ceremony (*via negativa*), redundant parallel discovery, and `<0.5x` positive outliers—rolling back prior mutations that degraded metrics.
   - Enforce hard line caps (`50 / 45 / 30 / 40L`: compress or prune to add, never endlessly append), keep `way-of-work` domain-pure (route domain craft to sibling skills), and write to the host-shared skill folder **strictly once at session closeout** while keeping all mid-run state isolated in container-private `/tmp`.

---

## 3. Suite Structure & `wow-*` Naming Convention

Only [`SKILL.md`](./SKILL.md) registers in Crush's top-level skill catalog (1 system-prompt entry). Every sub-skill lives inside `playbooks/`, `personas/`, or `calibration/` and uses a **`wow-` prefix + lifecycle phase (`01..06`) or squad tag (`plan`, `exec`, `qa`, `fix`, `evo`)** so files are immediately recognizable in file trees, editor tabs, `git diff`, and fuzzy search:

```text
data/shared/skills/way-of-work/                  # Mounted rw in Crush at /home/sandbox/.shared/skills/way-of-work/
├── README.md                                    # Human-only architectural guide (never loaded by agents at runtime)
├── SKILL.md                                     # <=50L: Aggressive auto-trigger, Gate 0 fast-exit, Manager mandate, router
├── playbooks/                                   # <=45L each: Manager phase sub-skills (loaded lazily via `view`)
│   ├── wow-01-discover-and-plan.md              # Phase 01: Tier 1-3 right-sizing, discovery scouts, solution planning
│   ├── wow-02-build-dag.md                      # Phase 02: /tmp bus init, E2E forecast, parallel DAG & disjoint-write proof
│   ├── wow-03-dispatch-wave.md                  # Phase 03: Batched `agent_dispatch` waves, `wow` MCP sync, timers, receipts
│   ├── wow-04-verify-and-integrate.md           # Phase 04: `scrum-master` standup, `integrator` fan-in, 5-domain matrix
│   ├── wow-05-unblock-and-resume.md             # Phase 05: Contention vs stall circuit breakers, Solver/Pivot, auto-resume
│   └── wow-06-critique-and-learn.md             # Phase 06: 9 control metrics, E2E retro, recursive skill mutation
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

Companion deterministic MCP server (`data/shared/mcp/wow-mcp.py`, registered in `data/shared/mcp/servers.json` as `"wow"`):
- **`wow_init` / `wow_plan_dag` / `wow_next_wave`:** Owns `/tmp/wow-<sid8>-<goal>/` creation, structural turn/time estimation from `wow-baselines.md`, cycle & disjoint `write_scope` validation, oversize (`>15t / >240s`) split warnings, topological parallel wave scheduling (`K=4` read-only / `K=2` heavy), and buffered critical-path E2E forecasts.
- **`wow_wave_start` / `wow_wave_done` / `wow_log_signal`:** Renders canonical `agent_dispatch` prompts and `/tmp` packet paths, measures Manager-owned wall-clock durations (zero subagent `date +%s` calls), tracks partial-wave async arrivals (`KEEP_WAITING` vs `WAVE_COMPLETE`), checks disk packet line caps (`CHS`) & extracts `SKILL_FEEDBACK`, computes all 6 metrics + `control_actions`, and generates exact `todos_payload` JSON.
- **`wow_retro_report` / `wow_closeout`:** Computes counterfactual minimum-wave DAG replay, multi-container timestamp overlap, prior-mutation regression warnings, survivorship-free damped (`0.7*old + 0.3*obs`) baseline updates, 24-file hard line-cap enforcement, and atomic `wow-run-history.jsonl` closeout.
- **LLM vs MCP Boundary:** Skill markdown files contain **only qualitative judgment** (triage, tier/persona choice, architecture, decomposition boundaries, domain execution, semantic peer conflict detection, red-teaming, root-cause/pivot diagnosis, and authoring sharper rules).

---

## 4. End-to-End Operating Lifecycle

### Aggressive Auto-Trigger + Cheap Gate 0 Fast-Exit
`SKILL.md` instructs the agent to load `way-of-work` on **any potentially non-trivial goal across any domain**—activating and taking its 10-second **Gate 0 Fast-Exit** (~450 tokens) is strictly preferred over skipping it because complexity was underestimated.

If **Gate 0** detects multi-part deliverables, unverified unknowns, multi-check/high-risk mutations, or parallelism/critique upside, the main agent enters **Manager Mode**:

```mermaid
flowchart TD
    REQ["User Goal (Any Domain)"] --> G0{"Gate 0: Structural Triage"}
    G0 -- "Trivial (All 4 Checks = No)" --> DIRECT["Fast-Exit: Solve Directly (0 Subagents, 0 /tmp Files)"]
    G0 -- "Non-Trivial" --> P1["Playbook 01: Right-Size Tier (T1 / T2 / T3) & Run Parallel Scouts"]
    P1 --> P2["Playbook 02: `wow_init` + Rolling-Horizon Micro-DAG (`wow_plan_dag`)"]
    P2 --> P3["Playbook 03: `wow_wave_start` + Timer + Parallel `agent_dispatch`"]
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

## 5. Out-of-Band Peer Context Bus (`/tmp/wow-<sid8>-<goal-slug>/`)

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

## 6. Smart Estimation & Nine Control Metrics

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
| **`W0S`** *(Wave-0 Start-Small)* | Rolling-Horizon Discipline | **`1`** | `0` (initial DAG `>3` nodes or non-recon/>90s Wave 0) -> trim speculative waves; run `<=90s` Wave-0 probe first. |
| **`MSS`** *(Micro-Scope Score)* | Brutal Scoping (`<=180s`/`<=12t`) | `>= 80%` | `<80%` -> `ENFORCE_MICRO_SCOPING_SPLIT_UNDER_180S` on remaining nodes. |
| **`FFV`** *(Fail-Fast Velocity)* | Rapid Pivot on Stalls | `<= 120s` | `>180s` median time-to-fail -> `SLOW_FAILURE_LEAK`: tighten check-in timers (`60–90s`) & turn caps. |

---

## 7. Unblocking, Drain-Before-Ask & Auto-Resume (Playbook 05)

When an approach stalls, the Manager never says *"try harder on the same path"*:
1. **Fresh-Context Recovery:** Point `wow-fix-blocker-solver` (for concrete errors/edit-hook blocks) or `wow-fix-pivot-strategist` (for timeouts/dead-end directions) directly at the stalled node's `/tmp` packet.
2. **Drain Independent DAG Branches First:** Complete every non-blocked wave/branch before interrupting the user.
3. **Single-Ask & Auto-Resume:** Auto-resolve low-divergence reversible defaults (logging them in `ledger.md`). Ask the user *only* on true hard gates (permissions/network, secrets, irreversible actions, high-divergence product choices) in one consolidated prompt—and **auto-resume all remaining waves to completion** as soon as they answer.

---

## 8. Recursive Self-Improvement & Multi-Container Safety

### How the Skill Suite Improves Session Over Session
1. **Distributed `SKILL_FEEDBACK`:** Every subagent reports flaws in its own persona card, brief, or estimate at the bottom of its `/tmp` handoff packet.
2. **End-of-Session Audit (`wow-evo-auditor`):** Compares E2E Forecast vs. Actuals, reviews `SKILL_FEEDBACK`, and inspects `tail -n 10 calibration/wow-run-history.jsonl` to check whether recent `skill_mutation`s improved or hurt metrics (prescribing an explicit **rollback** if a prior mutation degraded `FTR`, `CDO`, or `e2e_ratio` over `>=2` runs).
3. **Disciplined Mutation (`wow-evo-learning-curator` — 5 Anti-Bloat Laws):**
   - **Hard Line Caps (`wc -l` enforced):** `SKILL.md <= 50L`, `playbooks/*.md <= 45L`, `personas/*.md <= 30L`, `wow-baselines.md <= 40L`. Adding a rule at capacity requires compressing, generalizing, or pruning weaker lines—skills grow *denser and sharper*, never bloated.
   - **Domain Purity:** Orchestration/estimation/persona lessons stay in `way-of-work/`; reusable domain craft routes to sibling skills (e.g., `coding-lessons`, `verify-loop`); repo-specific quirks are never hardcoded.
   - **Damped Calibration:** `new = 0.7 * old + 0.3 * obs` prevents single-run outliers from swinging timers.

### Concurrent Bantha Container Safety
- **100% isolated mid-run state:** Concurrent Bantha containers run in separate project directories (separate `.crush/` DB & timers) and separate container-private `/tmp/wow-<sid8>-<goal>/` buses—**zero** writes to the shared skill folder occur mid-run.
- **Single end-of-session closeout write:** `wow_closeout` enforces all 24 file line caps, applies damped updates to `wow-baselines.md`, and appends 1 record to `wow-run-history.jsonl` stamped with `"container"`, `ts_start`, and `ts_end`; `.md` refinements perform a fresh `view` immediately before targeted `edit`.

### Inspecting Learnings as a Human
- View recent session telemetry & mutations: `tail -n 20 data/shared/skills/way-of-work/calibration/wow-run-history.jsonl`
- Audit exact self-improvements made by the team: `git diff data/shared/skills/way-of-work/`
