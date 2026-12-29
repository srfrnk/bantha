<!-- way-of-work skill set | kind: manager playbook (phase 03) | human docs: ../README.md -->
# Phase 03: Crush Wave Dispatch, Timers & Peer Bus Wire Formats (<=45 Lines)

## 1. Crush Wave Execution Loop (`wow` MCP Renders Prompts, Paths & Timers)
1. **Get ready wave:** Call `wow_next_wave(run_dir)` -> returns `ready_node_ids`, `partial_nodes`, `blocked_nodes`, `all_done`, and `control_actions` (honor any mid-run action before dispatching).
2. **Start wave:** Call `wow_wave_start(run_dir, node_ids=ready_node_ids)` -> stamps Manager wall-clock start and returns pre-rendered `dispatches` (`prompt`, `write_packet`), `timer_name`, `recommended_timer_s`, `waiting_phrase`, and `todos_payload`. Pass `todos_payload` directly to `todos`.
3. **Arm timer & batch `agent_dispatch`:** Call `set_timer(name=timer_name, interval_seconds=recommended_timer_s, repeat=false, message="Check-in: probe/extend or pivot per wow-05")` and emit all `dispatches` as parallel `agent_dispatch` calls in **one turn** with **write access enabled** (passing each `d.prompt` verbatim—never hand-assemble paths or prompts!).
4. **END TURN IMMEDIATELY:** Output ONLY `waiting_phrase` and stop—do **NOT** inspect project files, run `git diff`, or synthesize findings while waiting.
5. **Handle each subagent wakeup (`wow_wave_done`):** Call `wow_wave_done(run_dir, task_id, outcome="OK|PARTIAL|BLOCKED", turns_used=..., fpr_escapes=..., scr_conflicts=...)` and pass its `todos_payload` to `todos`:
   - `wow_wave_done` automatically verifies the packet on disk (`CHS`), extracts `SKILL_FEEDBACK`, and advances the active `todos` item across parallel siblings!
   - If `wave_complete == false`: output `"Waiting on remaining wave tasks."` and **end turn immediately**.
   - If `wave_complete == true`: call `cancel_timer(name=cancel_timer_name)` and call `wow_next_wave(run_dir)` for the next wave (or Phase 06 when `all_done == true`).

## 2. Peer Packet (`WRITE_PACKET`, `<=80L`) & Subagent Chat Receipt (`<=6L`)
- **Peer Packet (`handoffs/*.md <=80L`, `sync/*-scrum.md <=60L`; stdout `>20L` -> `raw/*.log`):** `SUMMARY`, `ARTIFACTS_AND_LOCATORS` (`file:line` or citation), `FINDINGS_OR_CHANGES`, `VERIFICATION_EVIDENCE` (`verified` vs `inspected`), `PEER_CONTRACTS` (`[FOR: <role/topic>]`), `OPEN_RISKS`, `SKILL_FEEDBACK: <none | 1-2 line critique of own persona/brief/estimate>`.
- **Manager Chat Receipt (ONLY text a subagent returns to Manager chat, `<=6` lines):**
```text
NODE: <node_id> (<persona>) | OUTCOME: OK|PARTIAL|BLOCKED | SCOPE_OK: yes|no | TURNS_USED: <used>/<max_turns>
SUMMARY: <1 concise sentence>
VERIFIED: <exact command/check + measured result, explicitly marking verified vs inspected>
PACKET: <exact WRITE_PACKET path>
FLAGS: <none | 1-line conflict, assumption, FPR_ESCAPE, or blocker>
```
