# C1 household declaration SQLite audit — 2026-10-24

Contract: planning `0ca57a3`, Layer 2 §2.9 and Layer 8 §13. The writer-thread
SQL operation appends immutable declaration revisions in a STRICT SQLite
table. Create and end are compared with the latest revision inside one
transaction. `operation_id` is unique: an exact request retry returns its
first stored result without mutation, while changed content rejects. Reads
rehydrate latest revisions after restart and return only declarations active
at the requested instant. Ended and expired declarations remain in audit,
and no stale current projection is exposed. The writer host supplies
WAL/FULL, serialization and durable completion; this slice adds no HA I/O.

## Five-method evidence

- **Decision table:** new create, exact retry, changed operation-id reuse,
  duplicate declaration id, valid end, stale end, restart read, and natural
  expiry have distinct assertions. Rejected transactions leave the audit
  unchanged.
- **Boundary values:** absent versus first revision, one versus two revisions,
  read at start/middle/end, zero versus multiple declarations, and operation
  with/without an explicit transaction.
- **MC/DC:** existing operation and byte equality independently select replay
  versus conflict; latest declaration presence and revision/content match
  independently select create/end acceptance; latest-revision and active-time
  predicates are exercised separately.
- **Property-based:** 1–25 independent declarations all survive a transactional
  write/read sequence with exact ids and count, using Hypothesis seed 3145.
- **Mutation testing:** temporary inversions of exact retry comparison,
  duplicate-id presence test and latest-revision `MAX`→`MIN` query were all
  killed by the focused suite (2, 6 and 1 failures). Bytecode was disabled
  and purged before/after each probe.

Focused storage tests: 7 passed. Full V3 suite: 3,602 passed, seed 3145,
with two benign pytest rewrite warnings. Ruff lint/format, mypy for 171
source files, and diff check passed. Remaining integration:
Layer-8 authenticated websocket commands must dispatch these operations on
the writer host and publish the successful result to the runtime evaluator.
