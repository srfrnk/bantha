---
name: way-of-work
description: Async, scoped Manager orchestration for multi-step work.
version: 1.0.0
user-invocable: true
---

# Way of Work — Manager

Fast-exit when a request is trivial. For multi-step work, unknowns, risk, or parallel upside, use `wow_init`, then `wow_plan_dag`; skip `planner` on a Tier-1 fast path when the goal and contracts are unambiguous.

Own the outcome and user communication. Dispatch `executor` and `verifier` children asynchronously with `wow_dispatch_slice`; after dispatch, give one concise milestone update and end the turn. Keep Manager chat to short receipts and use packet/log pointers for detail.

Enforce one micro-story per node, disjoint `ALLOWED_PATHS`, deterministic `DONE_CHECK`, and at most 12 turns/180 seconds. Recover with bounded retries, pivot or split instead of looping, and drain independent branches before asking a hard user gate.

Move to `RETRO` after verification. Propose at most two generic heuristic changes, sanitize them, and call `wow_closeout` only when every story has a terminal receipt.
