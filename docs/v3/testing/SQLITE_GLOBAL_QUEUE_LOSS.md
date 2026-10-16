# Durable open global queue-loss epoch — 2026-10-16

Planning Layer 0 §4.6 requires a global overflow opening and every further
baseline invalidation to be durable before records rely on them. The new
`GlobalEpochWrite` stores one open epoch under a stable owner-assigned id. It
keeps historical first/last lost instants separate from the invalidation instant
and append position. Exact replay is a no-op; extensions can widen the loss
range without moving invalidation; a further irreducible loss can advance the
position without regressing time. The `open_slot` uniqueness constraint permits
only one open epoch and can be cleared by a future proof-bearing closure
transaction. No closure or baseline validity is inferred from this operation.

The operation is designed for composition in `SQLiteTransactionWriter` with the
ordinary loss/fact batch. The caller must keep the epoch id across uncertain
retry and restart, dispatch opening/invalidation before or atomically with facts
that rely on it, and settle the matched writer receipt before any claim. These
owner duties are not implemented by the SQL value itself.

## Five-method evidence

- Decision table: absent id/open slot inserts; exact id/data replays; same id
  wider loss or later invalidation updates; different id while open, previously
  closed id, shrinking range, regressing position and changed instant under one
  position reject. An error after an earlier update rolls the transaction back.
- Boundary values: nonempty versus empty/oversized id; one versus two open
  epochs; same versus later append position/cycle; loss instant before, equal to,
  and after an advancing invalidation. A later invalidation may equal the latest
  known loss instant. Invalid stored instants cannot seed an extension. Closed
  `open_slot` is tested as a storage fixture only.
- MC/DC: the three independent rejection terms for range/position regression
  each have a case with the others false; the open-epoch rejection tests wrong
  id and closed slot independently. Same-cycle versus later-cycle invalidation
  tests exercise each time rule independently.
- Property based: 30 Hypothesis examples (seed 3145) widen the closed loss
  extent across generated endpoints, assert persisted extrema and exact replay.
- Mutation: pinned mutmut 3.8.0 in an isolated copy, only the new SQL module,
  selected test file, seed 3145, four children. Initial 132 mutants: 105 killed,
  27 survived. The non-equivalent `<` to `<=` at the known-loss boundary was
  killed by the equality regression test. A final source audit added validation
  of stored rows before update; fresh campaign: 149 mutants, 120 initially
  killed. The surviving replacement of stored `last_lost_at` during validation
  was killed by a corruption regression, alongside the equality mutant.
  Final 121 killed, 28 reviewed equivalents: 24 modify only exception wording;
  2 change the internal validation projection key while preserving size/type;
  2 substitute SQLite-constrained integer fields only inside a validation
  object, without changing any valid or writable row outcome. Zero
  timeout/error/skipped/untested.

Full V3 suite, Ruff, mypy and diff checks are recorded in `WORKING_CONTEXT.md`.
No live HA, restart owner or hardware test was run.

## Next dependency

Global closure requires a fresh complete HA intake, its full completed-cycle
append boundary, and matched durable accounting for facts, audits and continuity
through that boundary. The current types deliberately do not equate a bare
`CycleInputBarrier` or `CompletedCycleBoundary` with that proof. The future
closure operation must atomically persist its identity/accounting acknowledgement
and clear `open_slot`, while preserving per-key invalidation until valid fresh
baselines are acknowledged.
