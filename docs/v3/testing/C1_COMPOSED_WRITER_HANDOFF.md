# C1 composed writer handoff — 2026-10-24

Contract: planning `0ca57a3`, Layer 0 §4.7 and §4.6 writer semantics. A
reviewed composed SQL command now passes through the shared single-worker
`SQLiteWriterHost`. The owner exposes a typed manifest result only after
matching the completed attempt and settlement. A first write reports a
durable mutation; an exact retry is a no-op. A failed attempt remains
retained until explicit retry of the same command or abandonment; host
recovery is requested explicitly after abandonment. A transactional
validation failure is conservatively reported as uncertain by the generic
host, even when SQLite rolled it back. Actor authentication, cross-layer
staging and owner activation remain caller obligations.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | First commit, exact retry, simultaneous dispatch, failed review, different retained command, explicit abandonment and recovered next command. |
| Boundaries | Zero or one active attempt; first durable manifest versus 1–6 identical retries; retained versus cleared command. |
| MC/DC | Active attempt, retained command identity and explicit retry flag independently affect dispatch; completion error controls result release. |
| Property | Hypothesis generated 1–6 exact retries; only the first returns a mutating outcome and inserts a manifest. |
| Mutation | Suppressing mutation status, allowing a different retained command and retaining pending state after success each failed focused tests. |

Focused writer tests: 3 passed. Full V3 suite: 3,688 passed with seed 3145
and two benign pytest rewrite warnings. Ruff lint/format, mypy 179 sources
and diff check passed. No live HA command or pointer activation.
