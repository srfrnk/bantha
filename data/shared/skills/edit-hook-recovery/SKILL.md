---
name: edit-hook-recovery
description: Recover from edit-blocking diagnostics by fixing reported issues, rerunning diagnostics, and resuming the original change without bypassing or suppressing the hook.
version: 1.0.0
user-invocable: true
platforms: [linux, macos, windows]
tags: [diagnostics, editing, verification, typecheck]
category: software-development
---

# Edit-Hook Recovery

Use whenever an edit is rejected by a syntax/type verification hook, LSP diagnostic, or compiler error.

## Recovery loop

1. Read the exact diagnostics and relevant file context. Distinguish environmental missing-import errors from actionable type or syntax errors.
2. Fix every reported issue in the affected file, including pre-existing or unrelated issues, using allowed editing tools and preserving the surrounding style.
3. Rerun `pyright`/`lsp_diagnostics` and `py_compile` as appropriate. Repeat until the blocker is cleared before resuming the original change.
4. After the original edit succeeds, run narrow tests, feasible broader tests, and the git diff audit.
5. If the hook still rejects every allowed edit method after the fixes, report the exact diagnostics and hook limitation. Do not claim completion or bypass the hook.

Temporary copies may validate a candidate fix, but they do not replace fixing the repository file through an allowed editing path.
