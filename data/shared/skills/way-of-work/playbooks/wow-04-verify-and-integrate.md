<!-- way-of-work skill set | kind: manager playbook (phase 04) | human docs: ../README.md -->
# Phase 04: Scrum Standup, Seam Integration & Domain Verification (<=45 Lines)

## 1. Scrum Convergence (`wow-exec-scrum-master.md`)
Run after any wave with `>=2` parallel agents, before `wow-exec-integrator.md`, or whenever any receipt reports `FLAGS != none`:
- `wow-exec-scrum-master.md` reads wave `handoffs/*.md` + `ledger.md`, reconciles `[FOR: ...]` peer contracts, flags **parallel assumption conflicts** (`SCR`), prunes any `>80`-line packet (`CHS`), updates the 6 live wave metrics + recalibrates next-wave timers via `ECE`, rolls up `SKILL_FEEDBACK`, writes `/tmp/wow-<run_id>/sync/<wave>-scrum.md` (`<=60` lines), and returns an `<=8`-line Standup Pulse to Manager chat.
- Downstream waves receive `READ_PACKETS: /tmp/wow-<run_id>/sync/<wave>-scrum.md` (turning `N x M` reads into `1`).

## 2. Deliverable Fan-In (`wow-exec-integrator.md`)
Whenever `>=2` parallel `wow-exec-stage-executor.md` branches feed a shared artifact or cross-module boundary, dispatch `wow-exec-integrator.md` with `sync/<wave>-scrum.md` to wire interfaces, unify document voice/terminology, or consolidate data outputs before final verification.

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
