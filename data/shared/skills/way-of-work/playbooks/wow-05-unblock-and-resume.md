<!-- way-of-work skill set | kind: manager playbook (phase 05) | human docs: ../README.md -->
# Phase 05: Circuit Breakers, Unblocking Ladder & Auto-Resume (<=45 Lines)

## 1. Short-Timer Checkpoint: Probe, Extend, or Fail Fast
- **Delegated Progress Check (`15–30s`):** When a short `60–180s` wave timer fires while a subagent is still running, do not guess or inspect files yourself—optionally dispatch a tiny `max_turns=3` (`15–30s` timer) `wow-exec-scrum-master.md` check on `/tmp/wow-<run_id>/` (or `job_output`) to verify forward progress and recommend `EXTEND` vs `PIVOT/STOP`.
- **Healthy Progress or Systemic Contention (`ECE > 1.4` across healthy siblings):** If confirmed making clear progress (or host GPU queue is busy across concurrent containers), grant **one short `+60–90s` extension** via `set_timer` (and lower `max_parallel_k` if queue-bound).
- **True Node Stall / Drift / Wrong Direction:** Lone outlier looping, over-scoped, `OUTCOME: BLOCKED`, or 2 failed checks on the same root issue = **fail fast**. Cancel timer (`cancel_timer(name=timer_name)`), stop grinding, and pivot or spawn a narrower follow-up subagent.
- **Mandatory `PARTIAL` Disposition (Never Drop Remainders):** `wow_next_wave` surfaces `partial_nodes`—every unfinished slice MUST get one explicit action: (1) **Follow-up node** added via `wow_plan_dag` for *only* the unfinished remainder (with `deps` pointing to the `PARTIAL` node so it reads its packet), (2) **Recovery** node (`wow-fix-blocker-solver.md` / `wow-fix-pivot-strategist.md`), or (3) **Explicit External Gap** logged via `wow_log_signal` and surfaced in the final report when impossible in the sandbox.

## 2. Three-Rung Escalation Ladder (Via Peer Bus Pointers)
1. **Rung 1 — Specialist Recovery (Fresh Context, Zero Manager Log Dumps):**
   - *Concrete error, failing check, or edit-hook diagnostic:* Dispatch `wow-fix-blocker-solver` pointed directly at the stalled node's `handoffs/*.md` (and `raw/*.log` if needed). Honors `edit-hook-recovery` on hook blocks.
   - *Approach timed out, dead-end path, or exploded scope:* Dispatch `wow-fix-pivot-strategist` pointed at `handoffs/*.md` + `ledger.md` to abandon the dead path and return 2–3 orthogonal directions or narrower node splits.
2. **Rung 2 — Drain All Independent DAG Branches First:**
   - Never pause the session while non-blocked DAG branches can still execute and pass verification. Drain every runnable independent wave first.
3. **Rung 3 — Ambiguity Triage & Single-Ask User Gate:**
   - *Reversible ambiguity with a clear best default:* Choose the default, log it via `wow_log_signal(run_dir, decision=...)`, **keep executing automatically**, and highlight it in the final report.
   - *Hard user gate* (sandbox network/permission grant, missing secret/input, destructive/irreversible action, high-divergence product choice): Ask **all** pending questions in **one crisp turn** (2-line context, options with `(Recommended)` first, state that execution will auto-resume upon reply).

## 3. Auto-Resume & Consolidated Report Contract
When the user replies (or blocker clears), call `wow_log_signal(run_dir, decision=..., user_signal=...)`, update remaining nodes via `wow_plan_dag` if needed, and **automatically drive all remaining waves (`wow_next_wave`) through final verification and Phase 06 closeout** without step-by-step check-ins. Deliver **one consolidated report** ending with `wow_closeout`'s 3-line footer.
