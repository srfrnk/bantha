---
name: coding-lessons
description: General coding lessons distilled from human code review of this project (Stage C dedup/consensus work). Apply on ANY coding task — writing, reviewing, or modifying code, scripts, Dockerfiles, Helm charts, build tooling, tests, or docs. Covers completeness sweeps, cache-invalidation coverage, resource-aware concurrency, boundary-correct numerics, determinism, parameter semantics, dead-code hygiene, and verification depth.
---

# Coding Lessons: Distilled From Human Review

Every rule below maps to a real correction a reviewer had to make on
agent-written code. All of these passed `ruff` and every test runnable in
the dev sandbox — lint and partial unit tests do NOT catch these classes.
Apply as a checklist on any code change, not just refactors.

## 1. Completeness: a rule you establish applies to EVERY instance

When you introduce or enforce a pattern (module entrypoint form, tagging
scheme, import style, required config value), grep the whole repo — code,
Argo/Helm templates, Dockerfiles, Makefiles, scripts, tests, and ALL
docs including module-level `src/<stage>/README.md` — and fix every instance
in the same change. Declaring something "out of scope because the plan didn't
list it" is invalid when a project invariant (e.g. Zero Silent Failures)
covers it.

Real misses: a stage converted to `python -m` in its YAML template but not in
its Dockerfile ENTRYPOINT; a Helm value made required without updating test
invocations; a stale flat-path reference left in a module README after a
module move; dual-path import shims kept alive under a scope excuse.

## 2. Silent fallbacks are bugs, not robustness

Nested `try/except ImportError` blocks, lambda stub defaults, and
degradation shims mask missing dependencies and produce wrong results with
exit code 0. Hard-import or hard-fail. Same principle for data: never
invent, bridge, or proxy missing inputs (project-wide imperative).

## 3. Version/invalidation schemes must cover every input to the artifact

A content-hash used for cache invalidation or tagging must include everything
the artifact consumes — source trees AND dependency manifests
(`pyproject.toml`, `uv.lock`), configs, and baked assets. Miss one input and
the artifact goes stale silently.

## 4. Concurrency is memory-first, CPU-second

- Cap worker count by a memory budget on top of CPU availability. Forked
  workers multiply memory (COW pages copy on write under numpy/pandas);
  container cgroup limits turn over-subscription into OOMKills.
- Before forking while the parent holds a large heap: `gc.collect()` +
  `gc.freeze()` (with `gc.unfreeze()` in `finally`).
- Keep inter-process payloads compact: ship positional indices + scalars
  (tuples), materialize DataFrames/structs once on the owning side with
  vectorized assembly. Never ship per-row dicts across boundaries.
- Serial-vs-parallel equivalence must be tested on realistic inputs and
  locked as a regression test.

## 5. Determinism: never depend on incidental ordering

Set/dict/insertion iteration order varies with `PYTHONHASHSEED` across
processes and runs. Any iteration that can influence output content,
first-wins selection, or generated IDs must use an explicit canonical sort
key (e.g. `key=(str(color), str(raw_tid))`).

## 6. Numerics and parsing: test the boundary, both sides

- `np.sign(0) == 0`: guards like `np.where(|x| < eps, np.sign(x) * eps, x)`
  still divide by zero exactly at `x == 0`. Use forms that can never yield 0:
  `np.where(x >= 0, eps, -eps)`.
- Range validation checks BOTH ends (`num < 1 or num > 12`, not just the
  upper bound).
- Compute expensive values once and reuse; don't recompute inside sort keys
  or comparison tuples.
- When unifying parallel implementations (CPU/GPU), test cross-backend
  equivalence AND hand-computed boundary values (exact zero, clip limits),
  not just random inputs.
- Every heuristic repair, fallback, or reassignment pass must enforce an
  explicit domain/distance bound so it cannot make arbitrarily bad matches.

## 7. Parameter semantics: explicit checks, no truthiness

`if param:` silently swallows legitimate falsy overrides (`0`, `""`, `False`).
Use `if param is not None:` for every optional override parameter.

## 8. After any extraction/removal, audit for orphaned code

Refactors orphan variables and lines: grep every touched local through the
whole function before keeping a line "for safety" — a sign flip or
assignment that feeds nothing after extraction is dead code and must go.
Same for imports, COPY lines, docs references, and config keys.

## 9. Verification depth: semantic bugs survive lint + unit tests

Before claiming any code change is done:

1. Boundary probes: hand-compute behavior at 0, ±eps, clip limits, empty and
   single-element inputs.
2. Resource-aware runs for concurrency work: watch worker RSS, not just exit
   codes.
3. Hash-coverage checks: modify each class of input (source, manifest,
   config) and confirm the computed tag/hash actually changes.
4. Repo-wide greps for the OLD pattern returning zero hits.
5. Sandbox-blindspot audit: when a CLI or runtime (`helm`, `docker`, GPU) is
   absent in your sandbox, manually grep and inspect every test that depends
   on it whenever you change a required interface or config key.
6. Git staging hygiene: run `git status --short` and `git diff --cached --stat`
   before finishing to verify no stray or unrelated files are staged.
7. Real end-to-end run through the actual deployment path before "complete"
   (per the repo's Mandatory Completion Invariant).

## 10. Edit-hook recovery and completion honesty

When an edit is rejected by a verification hook, fix every reported diagnostic before retrying. Do not treat the first rejection as a hard blocker. Separate code issues from missing runtime or verification tools, and report exact commands and output for any remaining blocker.
