# A2 single-cycle overflow settlement — 2026-10-19

`OverflowCycleOwner` is a deliberately narrow admission and settlement owner for one completed cycle whose fact queue was empty at construction and overflowed before dispatch. It registers each original prepared fact before queue handoff, registers a separate loss obligation for each admission that discards work, and registers the completed-cycle marker. It releases a discarded fact's payload reference immediately, retaining only its order, instant, stream binding and original accounting identifier; only retained facts keep their prepared references. At dispatch it checks that the queue lease contains exactly the retained references, every discarded original has a matching stream or global loss marker, and no independent obligation was registered in its current inventory span. It composes `QueueAttemptBatchWrite` and returns the exact fact (`written` or `loss_declared`), loss and continuity membership from that SQL callback. Only the matched successful host completion resolves those identifiers and acknowledges the original queue attempt; a failure retries the lease with all identifiers pending.

The first regression failed at import before the owner existed. Real SQLite tests cover a retained fact plus an evicted original, a global marker with no retained fact, an independent audit refusal, the no-overflow boundary, and a pre-COMMIT exception followed by an exact retry. A Hypothesis case varies two through six admitted facts and checks that only the final retained ordinal is persisted while every original obligation settles. The queue and inventory remain pending after the worker returns and before matched settlement. A declared loss disqualifies orderly written drain. Six selected mutants were killed: misreport lost fact as written, retain a discarded payload, omit queue acknowledgement, omit loss registration, acknowledge a failed worker, and ignore the independent audit gate.

Verification: 6 focused tests and 2,729 full V3 tests passed with seed 3145; Ruff lint, touched-file format, mypy on 78 sources and diff check passed. No live HA or process-kill test ran.

Scope remains narrow: this owner does not authenticate active-generation producers, discover independent audits, cover multiple cycles, handle later admission while a worker is in flight, determine an uncertain prior COMMIT after its fact was evicted, seed baselines or issue inventory-complete, watermark or gap-closure proof. Accounting identifiers and small loss metadata still grow until settlement; this block does not prove a complete bounded-memory coordinator. Those cases need the wider A2 coordinator and real A1 producers; the process gap remains open.

## Successful COMMIT with a lost receipt

A follow-up real SQLite test injects an error after `SQLiteTransactionWriter.run` has committed and closed its connection. The host reports an uncertain outcome; the owner leaves the original identifiers and queue marker pending. An explicit retry opens a new writer, replays the same fact/loss/cycle transaction as an exact SQL no-op, and only then settles the original obligations and acknowledges the queue. The global epoch and cycle marker remain single rows. This covers one post-COMMIT receipt failure without later admission or eviction. Verification: 7 focused and 2,730 full V3 tests passed with seed 3145; Ruff lint/format, mypy on 78 sources and diff check passed. The six owner mutants remain killed.

## Inline audit event accounting

The owner now accepts an explicit `accounting_kind="audit"` for a prepared event fact. It registers the original audit identifier at its append position before queue admission. Overflow may discard that event; the same transaction records its stream loss, retained facts and cycle marker, then resolves the audit as `loss_declared` only on the matched successful receipt. A state fact cannot be classified as audit. Real SQLite tests cover both cases; the full V3 suite passed 2,754 tests, mypy passed on 79 sources, Ruff passed and eight selected owner mutants were killed. The caller still owns audit construction, source authority, append-once identity and complete admission; this narrow owner cannot discover an omitted audit.
## Baseline seed admission with overflow receipt, 2026-10-20

`OverflowCycleOwner.register_seed` now attaches a caller-validated
`BaselineSeedWrite` to the exact retained state fact and current global
invalidation. It keeps at most one pending seed per state key, removes a seed
whose fact is discarded or whose global invalidation changes, and composes
the remaining seed references into the same loss/fact/cycle SQLite batch.
Only the matched transaction settles the fact obligation; the durable seed
lookup remains false when the seed is discarded. This owner does not certify
producer freshness or complete HA intake.

Decision table: retained fresh seed, discarded seed and foreign equal-copy
reference; the first recovers the key only after COMMIT, the others do not.
Boundaries: one global opening, one retained seed, then a superseding
admission; no second payload queue is created. The seed namespace,
current-invalidation and original-reference checks each reject a mismatch.
Hypothesis varies seed payload length 1–30 and requires the same durable
reference after receipt. Three selected mutations that omit the seed,
retain a discarded seed or accept a foreign reference were killed. The first
SQLite regression failed at the missing `register_seed` API. Full V3:
2,789 passed (seed 3145); mypy 79 sources, Ruff and 11 selected owner
mutants passed. No live HA or process-kill test ran.
