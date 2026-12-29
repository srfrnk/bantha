<!-- way-of-work skill set | kind: manager playbook (phase 03) | human docs: ../README.md -->
# Phase 03: Crush Wave Dispatch, Timers & Peer Bus Wire Formats (<=45 Lines)

## 1. Crush Wave Execution Checklist
1. **Sync `todos` immediately:** Call `todos` (`{"todos": [...]}`) marking finished wave `completed` and current wave `in_progress` (keep exactly 1 item `in_progress` so `crush-todos-guard.py` and the 8-call `crush-todo-nudge-hook.py` stay clean).
2. **Arm wave timer:** `set_timer(name="wow-<wave>", interval_seconds=<wave_timer_s>, repeat=false, message="Wave <wave> timer elapsed: check ECE contention vs stall per wow-05")`.
3. **Batch parallel `agent` calls in ONE turn:** Emit every ready node in the wave (up to `max_parallel_k`) as concurrent `agent` tool calls in the same assistant turn. Pass file pointers—never paste upstream packet contents into Manager prompts!
4. **Close wave:** Call `cancel_timer(name="wow-<wave>")`, read ONLY the `<=6`-line chat receipts (do not `view` `handoffs/*.md` unless debugging an escalation), trigger `wow-exec-scrum-master` if `>=2` nodes ran or `FLAGS != none`, and update `ledger.md` + `todos`.

## 2. Literal Manager -> Subagent Dispatch Prompt (`<=12` Lines)
```text
1. Call `view` on `<skill_dir>/personas/<persona-file>.md` and obey its boundaries, circuit breaker, and output rules.
2. Execute ONLY this Node Brief:
NODE_ID: <wave>-<id> | PERSONA: <short-role> | RUN_BUS: /tmp/wow-<run_id>
GOAL: <single observable outcome>
READ_PACKETS: <comma-separated /tmp/wow-<run_id>/sync/... or handoffs/... paths, or NONE>
WRITE_PACKET: /tmp/wow-<run_id>/handoffs/<wave>-<id>-<short-role>.md (<=80 lines; heavy stdout -> raw/<wave>-<id>-<short-role>.log)
ALLOWED_SCOPE: <exact workspace paths/sections, /tmp/wow-<run_id> only, or READ_ONLY>
FORBIDDEN_SCOPE: <off-limits files, unrequested rewrites/formatters, preserve all existing uncommitted changes>
DONE_CHECK: <exact deterministic command(s) or domain verification rubric>
BUDGET: max_turns=<T> | est_s=<S> | max_same_error_retries=2 -> on limit STOP immediately, log blocker in packet, return BLOCKED.
```

## 3. Peer Packet (`handoffs/*.md`, `<=80L`) vs Manager Chat Receipt (`<=6L`)
- **Peer Packet (`WRITE_PACKET` file, read by peers/`scrum-master`, `<=80` lines):** Sections `SUMMARY`, `ARTIFACTS_AND_LOCATORS` (`file:line` or primary citation), `FINDINGS_OR_CHANGES`, `VERIFICATION_EVIDENCE` (`verified` vs `inspected`), `PEER_CONTRACTS` (tagged `[FOR: <downstream-role-or-topic>]`), `OPEN_RISKS`, `SKILL_FEEDBACK` (`none` or 1–2 line critique of own persona/brief/estimate).
- **Manager Chat Receipt (ONLY text returned to Manager in chat, `<=6` lines):**
```text
NODE: <wave>-<id> (<short-role>) | OUTCOME: PASS|PARTIAL|BLOCKED | SCOPE_OK: yes|no
TELEMETRY: turns=<used>/<max_turns> | elapsed_s=<actual>/<est_s>
SUMMARY: <1 concise sentence>
VERIFIED: <exact check/command + measured result, explicitly marking verified vs inspected>
PACKET: /tmp/wow-<run_id>/handoffs/<wave>-<id>-<short-role>.md
FLAGS: <none | 1-line conflict, assumption, or blocker>
```
