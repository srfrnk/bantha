<!-- way-of-work skill set | kind: manager playbook (phase 05) | human docs: ../README.md -->
# Phase 05: Circuit Breakers, Unblocking Ladder & Auto-Resume (<=45 Lines)

## 1. Short-Timer Checkpoint: Probe, Extend, or Fail Fast
- **Delegated Progress Check (`15–30s`):** When a short `60–240s` wave timer fires while a subagent is still running, do not guess or inspect files yourself—optionally dispatch a tiny `max_turns=3` (`15–30s` timer) `wow-exec-scrum-master.md` check on `/tmp/wow-<run_id>/` (or `job_output`) to verify forward progress and recommend `EXTEND` vs `PIVOT/STOP`.
- **Healthy Progress or Systemic Contention (`ECE > 1.4` across healthy siblings):** If confirmed making clear progress (or host GPU queue is busy across concurrent containers), grant **one short `+60–120s` extension** via `set_timer` (and lower wave `K` if queue-bound).
- **True Node Stall / Drift / Wrong Direction:** Lone outlier looping, over-scoped, `OUTCOME: BLOCKED`, or 2 failed checks on the same root issue = **fail fast**. Cancel timer (`cancel_timer(name="wow-<wave>")`), stop grinding, and pivot or spawn a narrower follow-up subagent.
- **Mandatory `PARTIAL` Disposition (Never Drop Remainders):** Every `PARTIAL` node's unfinished slice MUST get one explicit action: (1) **Follow-up node** for *only* the unfinished remainder (pass the `PARTIAL` packet to avoid rework; add to `todos`), (2) **Recovery** via `wow-fix-blocker-solver.md` / `wow-fix-pivot-strategist.md`, or (3) **Explicit External Gap** logged in `ledger.md` and surfaced in the final report when impossible in the sandbox (never claim full completion).

## 2. Three-Rung Escalation Ladder (Via Peer Bus Pointers)
1. **Rung 1 — Specialist Recovery (Fresh Context, Zero Manager Log Dumps):**
   - *Concrete error, failing check, or edit-hook diagnostic:* Dispatch `wow-fix-blocker-solver` pointed directly at the stalled node's `handoffs/*.md` (and `raw/*.log` if needed). Honors `edit-hook-recovery` on hook blocks.
   - *Approach timed out, dead-end path, or exploded scope:* Dispatch `wow-fix-pivot-strategist` pointed at `handoffs/*.md` + `ledger.md` to abandon the dead path and return 2–3 orthogonal directions or narrower node splits.
2. **Rung 2 — Drain All Independent DAG Branches First:**
   - Never pause the session while non-blocked DAG branches can still execute and pass verification. Drain every runnable independent wave first.
3. **Rung 3 — Ambiguity Triage & Single-Ask User Gate:**
   - *Reversible ambiguity with a clear best default:* Choose the default, log it in `ledger.md`, **keep executing automatically**, and highlight it in the final report.
   - *Hard user gate* (sandbox network/permission grant, missing secret/input, destructive/irreversible action, high-divergence product choice): Ask **all** pending questions in **one crisp turn** (2-line context, options with `(Recommended)` first, state that execution will auto-resume upon reply).

## 3. Auto-Resume & Consolidated Report Contract
The moment the user replies (or an external blocker clears), `view` `/tmp/wow-<run_id>/ledger.md`, record the decision into a bus note/brief, and **automatically drive all remaining DAG waves through final verification and Phase 06 closeout** without step-by-step check-ins. Deliver **one consolidated end-of-run report** covering outcome, verified deliverables, key assumptions, verification evidence (`verified` vs `inspected`), and the 3-line Phase 06 E2E Scorecard footer.
