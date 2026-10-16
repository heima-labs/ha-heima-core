# Global closure versus overflow during COMMIT — review, 2026-10-17

## Contract and implementation boundary

Planning Layer 0 §4.6 says admission, cycles and HA commands never block on the
retry queue; a further overflow while the chosen global-closure boundary is
being established leaves the same global gap open and requires a new attempt.
The closure boundary is the fresh complete intake plus the full completed-cycle
append/accounting prefix. The current V3 design uses one serialized SQLite
worker outside the HA event loop. `GlobalEpochClosureWrite` compares only the
persisted epoch and atomically clears its open slot with the receipt. Queue
overflow mutates `FactRetryQueue.global_loss` on the coordinator thread, before
its new marker can be dispatched to that busy worker.

Planning HEAD `a48a7a1` changed Layer 6 recipient preferences after the prior
implementation checkpoint; Layer 0 §4.6 is unchanged. This review changes no
normative specification or runtime code.

## Reproduced interleaving

An isolated script used the real `FactRetryQueue`, `SQLiteTransactionWriter`,
`GlobalEpochWrite` and `GlobalEpochClosureWrite`, with two thread events to hold
the worker inside its transaction before applying the close:

| Step | Coordinator memory | SQLite |
| --- | --- | --- |
| 1. Begin closure for epoch E | Global loss at append `(5, 1)` | E open; matching marker durable |
| 2. Worker enters close transaction | Same marker | E still open |
| 3. Admit another overflowing fact without waiting | Loss advances to `(11, 1)` | Worker cannot yet persist it |
| 4. Release worker | New loss remains pending | Old snapshot matches; close commits; E slot becomes NULL |

The script returned `new_loss_position=AppendOrder(cycle_id=11, ordinal=1)`,
`durable_open_slot=None`, `durable_closure_receipts=1`. The second admission
completed while the worker was held. This demonstrates that the current SQL
compare-and-set cannot enforce the §4.6 rule for an in-memory loss. It is a
diagnostic reproduction, not a live HA test; the script stayed under
`/private/tmp/heima_global_close_race_probe.py` and made no repository edits.

## Crash-window argument

Let `T` be the worker's last check of shared loss state and `C` its durable
COMMIT. Nonblocking admission can create a new in-memory loss between `T` and
`C`. The worker can then commit the old close. A crash after `C` but before the
new loss is durably written leaves the database indistinguishable from a run
with no second loss. A post-commit version check detects the race only while
the process survives; retrying or adding a second finalization transaction
relocates the same interval to its final COMMIT. A process-local lock held
through SQLite COMMIT can eliminate it only by making admission wait for that
I/O. The existing process-interruption gap from the last durable continuity
watermark can preserve conservative historical reads after a crash, but it does
not make the closed global-epoch row literally open.

## Product decision needed before live closure wiring

Two coherent contracts are available:

1. **Append-boundary cut (recommended).** Once every obligation through the
   completed-cycle boundary is durably accounted, that older epoch may close.
   Overflow at a later append position starts a new epoch, even if it occurs
   during the old close's COMMIT. The owner must suppress publication until the
   new loss is tracked, persist the new epoch in order, and use the unadvanced
   continuity watermark/process-interruption gap after a crash before that
   persistence. This preserves nonblocking admission and conservative reads,
   but changes §4.6's literal “further overflow while ... established leaves
   the global gap open” rule to a boundary-position rule.
2. **Literal same-epoch rule.** Keep any overflow before the closure COMMIT in
   the original open epoch. To guarantee that durable state through a crash,
   admission needs a serialization point with that COMMIT or a separate durable
   loss write before it returns. That permits admission to wait on storage and
   changes the current nonblocking rule and one-worker architecture.

Until one contract is approved, the existing closure SQL remains an internal
primitive and must not be dispatched by a live owner. No runtime closure,
watermark advance or complete-history claim follows from this review.
