# C1 impact confirmation guard — 2026-10-24

Contract: planning `0ca57a3`, Layer 0 §4.7. Before an impact-bearing
composed commit, the reviewed preview must still have the active base and
the exact reviewed fingerprint. The pure guard recomputes the canonical
record to reject fabricated metadata. Empty impact may proceed without a
reviewed fingerprint, but a supplied stale fingerprint still rejects.
Authentication, durable CAS, transaction and owner swap belong to the
future composed command; this guard alone does not authorize one.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | Current base plus exact digest accepts; stale base, absent required confirmation, stale digest and fabricated record reject; empty impact accepts without confirmation. |
| Boundaries | First composition with no base, empty versus one impact entry, and supplied versus absent fingerprint. |
| MC/DC | Base mismatch alone, missing review alone, reviewed digest mismatch alone and canonical record mismatch alone each reject while the other conditions are valid. |
| Property | The existing generated entry permutations preserve the canonical fingerprint used by confirmation, across 20 lists of 0–7 causes. |
| Mutation | Skipping each of the base, confirmation, reviewed digest and canonical-record guards failed focused tests. |

Focused impact tests: 6 passed. Full V3 suite: 3,669 passed with seed 3145
and two benign pytest rewrite warnings. Ruff lint/format, mypy 177 sources
and diff check passed. No live HA run or durable commit integration.
