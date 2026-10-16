# Durable ordinary queue-loss metadata — 2026-10-16

Planning Layer 0 §§4.4 and 4.6 require a stream loss boundary to be durable before
discarded facts can count as accounted. `sqlite_queue_loss.py` stages a persistent
bijection between compact stream reference and kind/WHAT/WHERE, then appends closed
ordinary `queue_overflow` intervals in an explicit writer transaction. The
binding may be written in the same transaction as its first marker. Exact replay
does not add rows. A wider marker after an uncertain commit may overlap an older
interval; consumers must union intervals for coverage. This is an internal storage
choice, not a new product rule or a watermark receipt.

The table uses canonical `LocationKey` JSON, including locations larger than a
marker payload. `LossBindingWrite` checks both sides of the bijection against
durable rows before insertion. `StreamLossWrite` checks the binding before every
marker. The caller composes these operations with fact/audit writes; a thrown
error rolls the whole transaction back under `SQLiteTransactionWriter`.

## Five-method test evidence

- Decision table: exact ref/stream replay is a no-op; same ref with changed kind,
  WHAT or WHERE fails; same stream with another ref fails; distinct stream/ref
  inserts. Bound marker inserts or replays; unbound marker fails and rolls back.
- Boundary values: empty snapshots, singleton marker, two-item batches,
  first/last representable instants, long canonical location, and a wider
  interval after exact replay. A reversed interval is rejected by the existing
  `StreamQueueLoss` contract before SQL.
- MC/DC: the binding lookup's `ref-match OR (kind AND WHAT AND WHERE)` is
  exercised by ref-only matches, an identical stream with a different ref, and
  independently changed kind, WHAT and WHERE under a different ref. No other
  compound Boolean expression was introduced in Python.
- Property based: 30 Hypothesis examples (seed 3145) generate nonempty Unicode
  references. Each exact replay leaves one canonical durable binding and one
  interval after a fresh database round trip.
- Mutation: pinned mutmut 3.8.0 on an isolated copy, only
  `storage/sqlite_queue_loss.py`, focused test file, seed 3145, max 4 children.
  Initial 74 mutants: 56 killed, 18 survived. Two behavioral survivors
  (`continue` to `break` after a replayed binding, and accumulated insertion
  result overwritten by the final row) led to new regression tests; both killed
  on rerun. Final 58 killed, 16 reviewed equivalents: 14 only change exception
  text and 2 change SQL keyword/identifier case (SQLite is case insensitive).
  Zero timeout/error/skipped/untested.

Final full V3 suite: 2,266 passed with Hypothesis seed 3145. Ruff check/format,
mypy and `git diff --check` passed. No live HA or hardware test was run.

## Remaining integration

Global loss epochs need their own durable invalidation and closure model. The
transaction composer must prove exact fact/audit/loss SQL membership and match the
writer completion to accounting obligations. A complete producer barrier and
watermark owner are still required before this table can authorize historical
coverage or latest-value validity.
