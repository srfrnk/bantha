<!-- way-of-work skill set | kind: manager playbook (phase 05) | human docs: ../README.md -->
# Phase 05: Circuit Breakers, Unblocking Ladder & Auto-Resume (<=45 Lines)

## 1. Distinguish Contention vs True Stall (Calibrated Circuit Breaker)
- **Systemic Contention (`ECE > 1.4` uniformly across healthy parallel siblings):** Shared host GPU/CPU queue is busy (e.g., concurrent Bantha container). Do **not** false-pivot—scale remaining wave timers by `ECE` and lower wave concurrency `K` (e.g., `3 -> 2` or `1`).
- **True Node Stall / Wrong Direction:** Lone outlier hitting timer/turn ceiling, `OUTCOME: BLOCKED`, or 2 failed verification loops on the same root issue = **wrong approach or oversized node**. Cancel wave timer (`cancel_timer(name="wow-<wave>")`) and stop grinding on that path.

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
