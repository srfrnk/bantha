---
name: engineering-principles
description: Universal design and coding principles for architecture, reliability, security, and testability across any project.
---

# Engineering Principles

Apply these principles during design, implementation, and review across all coding tasks:

1. **Isolate pure domain logic from I/O and frameworks** — no eager framework imports at package root; keep business rules testable without the server, DB, or network.
2. **Prefer the simplest tool that meets the contract (KISS/YAGNI)** — use stdlib and minimal dependencies unless a library solves a real requirement you cannot cleanly implement.
3. **Design for concurrency and crash recovery, not just the happy path** — make state transitions atomic, bound retries, and ensure interrupted work can safely resume or expire.
4. **Validate at the point of use, not only at input time** — assumptions checked earlier can go stale before execution; re-verify security- and invariant-critical conditions right before acting.
5. **Persist state whose loss breaks correctness** — anything that guards retries, limits, or coordination must survive process restarts.
6. **Fail closed on untrusted input and unsafe defaults** — disable implicit behaviors (redirects, unbounded retries, open fallbacks, missing timeouts) unless explicitly required.
7. **Own the full process lifecycle** — handle shutdown signals, drain in-flight work, and release resources explicitly.
8. **Inject non-determinism for fast, reliable tests** — pass clocks, randomness, and external transports as dependencies so tests are deterministic and fast.
9. **Verify, don't assume** — run tests in the target environment and distinguish verified behavior from code inspection.
