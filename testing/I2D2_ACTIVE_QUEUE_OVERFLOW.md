# I2d2 — Bounded active queue and durable overflow opening

The active cycle now uses one bounded owner for ordinary cycle batches and
overflow batches. It reuses `OverflowCycleOwner`'s exact loss accounting and
`QueueAttemptBatchWrite`, preserving the existing serialized writer. A full
queue durably opens a global loss epoch; if its cycle marker is discarded,
the process interruption cannot close from that cycle. A later retained
marker can close the process interruption, while the global loss remains open
and independently limits historical coverage. A later marker-only overflow
extends the same epoch with an invalidation instant covering the lost marker.

The initial HA generation has one transition per Sensor/channel per cycle,
so ordinary stream collapse and event loss need a multi-cycle/retry producer
before they are reachable from this adapter. I2d3 must add the fresh-intake
global closure and progressive baseline seeds; this slice leaves the epoch
open and never asserts a recovered baseline. Writer failure retry remains a
separate I2d3 path.

Verification: 4,515 V3 tests passed with `pytest -o asyncio_mode=auto`;
Ruff on changed files and mypy on 280 sources passed. Focused tests cover
global loss opening, process closure suppression when the marker is lost,
later ordinary cycle admission under an open epoch, marker-only extension,
exact accounted fact obligations, and committed writer outcomes.

Mutmut scope: `ActiveCycleQueueOwner.dispatch`,
`OverflowCycleOwner._apply_discarded`, `_LossAccounting.irreducible`:
212 generated/tested; 161 killed; 19 message-only survivors; 32 other
survivors. The 32 comprise invariant-only mutations of private guards,
internal map labels, and strict zip after an explicit length check, plus
ordinary-loss merge, baseline-seed and writer-failure retry paths not yet
consumed by this active generation. The latter contract gaps are assigned
to I2d3. The mutator initially survived on omitted fact accounting and
writer mutation outcome; focused assertions killed both.

Test-only-reachable modules (`scripts/v3_code_economy.py`): 73 → 71.
