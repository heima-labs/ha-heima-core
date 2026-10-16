# Durable global queue-gap closure primitive — 2026-10-16

Planning Layer 0 §4.6 requires a fresh complete intake, a completed cycle's
full append boundary, and settled durable accounting before an open global gap
can close. `compose_global_epoch_closure` requires the *original* intake barrier
held by the completed-cycle snapshot, a cycle after invalidation, an intake
instant after the last known loss and invalidation, and a complete accounted
prefix. The receipt records the intake generation/fingerprint/count, intake and
final append ordinals, and the accounting run/sequence. The SQL operation
compares the whole persisted epoch snapshot and atomically inserts that receipt
while clearing `open_slot`. Exact replay is inert; a changed epoch, another open
epoch, conflicting receipt or inconsistent slot/receipt rejects. Transaction
failure rolls both changes back. No coverage watermark or per-key baseline is
advanced by this primitive.

This is **not connected to live admission**. A new overflow may be present in
memory while an async SQL closure is in flight; a database compare-and-set
cannot see it. Before wiring this operation, the queue owner must establish a
nonblocking admission/closure fence that prevents such a loss from being
silently closed, including the crash window before its durable loss write. It
must also supply true fresh HA read provenance, active staged generation,
complete read-binding inventory, every accepted obligation, and trusted matched
receipts. The public composer accepts those existing trusted inputs; it cannot
infer omitted producers or verify SQL callback truthfulness.

## Five-method evidence

- Decision table: matched intake/accounted full cycle plus unchanged open epoch
  closes; exact replay is inert. Missing/foreign epoch, changed persisted loss,
  mismatched barrier, unaccounted append, incomplete inventory, blocked producer,
  stale intake, mismatched closed receipt, and inconsistent slot/receipt reject.
  A second epoch can open after closure but an old replay then rejects. A later
  DAG append becomes eligible only after a real matched writer receipt.
- Boundary values: empty cycle and zero staged bindings can close with valid
  health; one append before or after intake blocks while pending. Intake at the
  invalidation instant rejects, later succeeds; intake exactly at a later loss
  instant rejects independently. One open epoch closes; absent/two matching
  rows reject. Closed matching receipt replays, differing receipt rejects.
- MC/DC: the persisted-epoch decision varies row count and row data separately;
  the intake-time decision varies last loss and invalidation independently;
  the open-state decision varies slot and pre-existing receipt separately.
  The underlying prefix gate's inventory, pending and producer-blocked terms
  have independent tests here. SQL row-count failure after UPDATE is not
  reachable without a concurrent writer inside the same SQLite transaction.
- Property based: 20 Hypothesis examples, seed 3145, vary the fresh later
  intake instant and assert exactly one closure receipt and inert replay in a
  real SQLite database.
- Mutation: mutmut 3.8.0, isolated copy, only the new SQL module and its focused
  tests, seed 3145, four children. Initial 151 mutants: 115 killed, 36 survived.
  The surviving `<` for the last-loss equality boundary exposed a missing
  case; after adding it, a fresh run killed **116/151**. The 35 survivors were
  reviewed: 31 change exception text only, two change SQL identifier/keyword
  case under SQLite's case-insensitive grammar, and two change a validation-only
  projection key to same-length text. Zero timeout/error/skipped/untested.

The V3 suite, Ruff, mypy and diff results are in `WORKING_CONTEXT.md`. Tests
use local SQLite and a local writer host; no live HA or hardware test ran.
