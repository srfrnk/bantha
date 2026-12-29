<!-- way-of-work skill set | kind: manager playbook (phase 03) | human docs: ../README.md -->
# Phase 03: Crush Wave Dispatch, Timers & Peer Bus Wire Formats (<=45 Lines)

## 1. Crush Wave Execution Checklist (Async `agent_dispatch` + Ruthless Delegation)
1. **Sync `todos` immediately (Task-Specific Status + Front-Loaded Human Times):** Call `todos` (`{"todos": [...]}`) with **task-specific titles** (no internal IDs or vague labels) and front-loaded human durations (`1h 5m`, `2m 30s`, `45s`) in **both `content` and `active_form`** so right-truncation never hides them: completed `[OK|PARTIAL|BLOCKED <act> | est <est>] <title>`, active/pending `[est ~<est>] <title>` (1 `in_progress` item; include global `E2E ~<time>`).
2. **Arm short wave timer:** `set_timer(name="wow-<wave>", interval_seconds=<60-120 recon/plan/qa, 120-240 exec; NEVER 600>, repeat=false, message="Wave <wave> check-in: probe/extend or pivot per wow-05")`.
3. **Batch parallel `agent_dispatch` calls in ONE turn (with write access for `/tmp`):** Ensure `/tmp/wow-<run_id>/{handoffs,sync,raw}` + `ledger.md` exist first, then emit every ready node via `agent_dispatch` with **write access enabled** (so read-only roles can still write `WRITE_PACKET` under `/tmp/wow-<run_id>/`, while `ALLOWED_SCOPE` forbids touching project files). Use the exact literal template below—never freehand prose.
4. **END YOUR TURN IMMEDIATELY:** Output ONLY `"Waiting on <task-specific topic>."` (no internal wave IDs like `W2`) and stop—do **NOT** debate status phrasing, inspect repo files, run `git diff`, probe tools, or manually synthesize reports while waiting; each `agent_dispatch` report wakes your next turn automatically.
5. **Close wave on wakeup:** Call `cancel_timer(name="wow-<wave>")`, read ONLY `<=6`-line receipts, dispatch `wow-exec-scrum-master.md` (write access for `/tmp/wow-<run_id>/`) to reconcile `>=2`-agent waves, and update `ledger.md` + `todos`.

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
