<!-- way-of-work skill set | kind: manager playbook (phase 04) | human docs: ../README.md -->
# Phase 04: Scrum Standup, Seam Integration & Domain Verification (<=45 Lines)

## 1. Scrum Convergence (`wow-exec-scrum-master.md` — Semantic Alignment Only)
Run after any `>=2`-agent parallel wave feeding downstream nodes, before `wow-exec-integrator.md`, or whenever a receipt reports `FLAGS != none`:
- `wow-exec-scrum-master.md` reads wave `handoffs/*.md` + `ledger.md`, reconciles `[FOR: ...]` peer contracts, hunts for **parallel assumption clashes** (reporting conflict count in `FLAGS` so `wow_wave_done` logs `scr_conflicts`), prunes any `>80`-line packet, and writes `/tmp/wow-<run_id>/sync/<node_id>-scrum.md` (`<=60` lines). (`wow` MCP owns all metric/timer math—Scrum Master never computes metrics or timers.)

## 2. Deliverable Fan-In (`wow-exec-integrator.md`)
Whenever `>=2` parallel `wow-exec-stage-executor.md` branches feed a shared artifact or cross-module boundary, dispatch `wow-exec-integrator.md` depending on the `sync/<node_id>-scrum.md` node to wire interfaces, unify document voice/terminology, or consolidate data outputs before final verification.

## 3. Independent Verification Gate (`wow-qa-stage-verifier.md` + `wow-qa-peer-critic.md`)
Never unlock dependent waves or claim task completion on unverified assertions. On T2/T3 (or any critical mutation, or if `FPR > 0`), dispatch `wow-qa-stage-verifier.md` separate from the executor. On T3, also run `wow-qa-peer-critic.md` to challenge semantic edge cases and hidden assumptions.

## 4. Domain-Agnostic Verification Matrix
| Domain | Mandatory Deterministic / Primary-Source Evidence (`verified` != `inspected`) |
| :--- | :--- |
| **Software / Code** | Compiler/LSP diagnostics (`lsp_diagnostics`, `tsc`, `pyright`, `cargo check`) -> targeted unit test -> broad suite -> `git diff` & completeness sweep (follow `verify-loop` & `edit-hook-recovery`; never bypass hooks). |
| **Research / Analysis** | Exact primary locators (`source:section/line`), cross-source contradiction check, explicit *Verified Fact* vs *Inference* split. |
| **Data / Quantitative** | Tool/script-computed figures (cite exact command; zero mental math), boundary/null/empty sanity probes, reproducible output check. |
| **Writing / Docs / Plans** | Prompt-constraint & rubric checklist, cross-section term/number/link consistency sweep, audience fit, zero `TODO`/placeholder leaks. |
| **Ops / Config / Infra** | Schema/dry-run validation, blast-radius & rollback check, before/after diff, explicit report of any check blocked by sandbox limits. |
