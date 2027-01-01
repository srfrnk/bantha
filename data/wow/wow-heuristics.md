# Way of Work Heuristics

Generic workflow learning; keep this file domain- and user-agnostic.

- Fast-exit trivial requests; delegate only multi-step work with unknowns, risk, or independent branches.
- Start with a small read-only probe when the approach is unconfirmed. Split any node exceeding 12 turns or 180 seconds.
- Prefer the simplest approach. Pin shared contracts before parallel work and keep write scopes disjoint.
- Dispatch fresh child sessions asynchronously; keep Manager receipts concise and send verbose output to logs.
- Recover bounded failures with at most two retries of the same error. Pivot or split instead of repeating a failed approach.
- Treat verifier evidence as authoritative. Separate verified results from inspected claims and flag false-pass escapes.
- Preserve existing work. Never edit outside the declared scope; unlock self-editing explicitly.
- At closeout, retain only generic, sanitized lessons and damped calibration updates. Never persist host paths, project names, or runtime identifiers.
