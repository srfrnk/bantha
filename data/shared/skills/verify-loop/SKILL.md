---
name: verify-loop
description: "A deterministic feedback loop for validating code: diagnostics -> narrow tests -> broad tests -> git diff audit, including edit-hook recovery. Use after every code modification before claiming completion or committing, AND whenever you are about to claim code compiles, passes tests, or matches its spec - including reviewing code you did not write. Never report 'no errors' without running it."
version: 1.0.0
user-invocable: true
platforms: [linux, macos, windows]
tags: [verification, testing, diagnostics, typecheck, git]
category: software-development
---

# Deterministic Verification Feedback Loop

Whenever modifying code, never rely on LLM intuition or assumptions to know if the changes work. Execute this 4-step deterministic loop to ensure complete correctness.

## The 4 Verification Stages

```
[1. LSP Diagnostics & Typecheck] -> [2. Targeted Unit Test] -> [3. Broad Test Suite] -> [4. Git Diff Audit]
```

### Stage 1: Compiler & LSP Diagnostics
Immediately check touched files for compiler and type errors:
- **LSP Tool**: `lsp_diagnostics(file_path="/absolute/path/file.ts")`
- **TypeScript**: `tsc --noEmit` (or `npm run build`)
- **Python**: `python3 -m py_compile path/to/file.py` or `pyright path/to/file.py`
- **Go**: `go vet ./...` or `go build -o /dev/null ./...`
- **Rust**: `cargo check`

*Gate: If any diagnostic or compile error exists, fix it immediately before proceeding to tests. If an edit is rejected by a verification hook, follow the `edit-hook-recovery` skill: fix every reported issue, rerun diagnostics until clear, then resume the original edit. Never bypass or suppress the hook or declare a hard blocker before exhausting allowed fixes.*

### Stage 2: Targeted Unit Test
Run the specific test covering the touched module:
- TypeScript/Node: `node tests/unit/targeted.test.js` or `npm test -- -t "test name"`
- Python: `python3 -m unittest path/to/test.py` or `pytest path/to/test.py`
- Go: `go test -v -run TestTargetFunction ./path/...`
- Rust: `cargo test target_function`

*Gate: Verify that test assertions pass and no regressions occurred in the unit.*

### Stage 3: Broad Verification / CI Suite
Run the repo's full test suite:
- `npm test` / `make test` / `pytest` / `cargo test`

### Stage 4: Git Diff Audit
Review the minimal diff:
```bash
git diff --stat
git diff path/to/file
```
Verify that:
1. No unwanted debugging artifacts or print statements were left behind.
2. No unrelated files were accidentally touched.
3. Whitespace and formatting comply with the repository style.
