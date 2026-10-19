# A2 queue-attempt SQL composition — 2026-10-19

This block adds `storage/sqlite_queue_attempt_batch.py`. It accepts one original `FactQueueAttempt` snapshot and, in one caller-owned SQLite transaction, writes staged stream bindings, a global invalidation or stream loss marker, the matching leased cycle facts/marker, then baseline seed references. It requires each cycle fact to be the identical prepared object in the lease; a baseline seed must reference one of those facts. It returns only whether its SQL mutated data. It does not acknowledge the queue or claim complete A1 accounting, active producer authority, intake, watermark or global closure.

The primary regression first failed at import because the compositor did not exist. A real SQLite worker was held while later admission evicted its leased fact. Both the successful and pre-COMMIT failure outcomes leave the later stream marker for the next attempt; the failed path never resurrects the detached fact. A second held-worker case extends a global marker after its older snapshot was leased; the old receipt cannot clear the new marker, and a later transaction advances the same epoch. A seed mismatch rolls back its global marker and fact batch together. Exact replay of the same fact snapshot is a SQL no-op.

Five-method evidence:

- **Decision tables:** prior write success/failure; fact/stream-marker batch, global marker-only batch, and global marker followed by seed; present/missing epoch id and staged stream binding.
- **Boundary values:** queue at the global reserve, exact room for retained facts plus one stream marker, no leased fact for a marker-only attempt, and one leased fact versus an equal but distinct prepared object.
- **MC/DC:** the independent lease length/identity, global-marker/epoch-id, staged-stream and seed-membership gates have separate accepting and rejecting cases.
- **Property-based testing:** Hypothesis varies cycle ids 1–30 and confirms a value-equal copy can never replace the exact leased prepared reference.
- **Mutation testing:** four selected mutations were killed: accept a copied fact, omit global invalidation, omit stream loss and omit baseline seed. This is selected semantic mutation evidence, not a global score.

Verification: 8 focused tests and 2,715 full V3 tests passed with seed 3145; Ruff lint/full format on 208 Python files, mypy on 77 sources and `git diff --check` passed. No live HA, process-kill or hardware test ran. The next A2 block must join this compositor to an admission owner that registers each fact, independent audit, loss and continuity obligation and only acknowledges a queue snapshot after exact matched writer settlement. An in-flight fact discarded before a failed or uncertain old write needs an explicit loss-declaration resolution; this block intentionally grants no accounting receipt for it.
