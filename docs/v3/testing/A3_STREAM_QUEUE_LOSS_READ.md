# A3 — durable ordinary queue-loss coverage, 2026-10-21

**Contract:** planning `e92234c`, Layer 0 §§4.0, 4.4 and 4.6. A discarded
event or state transition has an inclusive `queue_overflow` interval for its
own `(kind, fact_type, Location)` stream. A read of another stream must not
inherit that loss. Pending loss boundaries and corrupt durable metadata must
never produce optimistic complete coverage.

`ReadStreamQueueLossCoverage` reads the binding and durable loss rows for the
caller-declared required streams in one SQLite transaction. It validates the
durable binding against the staged identity, treats malformed intervals and
unacknowledged pending boundaries as `continuity_metadata_unknown`, and
passes inclusive loss intervals to the existing endpoint-aware coverage
calculator. Overlapping extension rows are interpreted as union coverage.
This is one **partial coverage input**: a `complete` value here means only that
this source found no required ordinary queue loss. Process, clock and global
gaps, per-key baseline validity, source availability and retention remain
independent. The caller must truthfully supply the pending-boundary status.

| Technique | Evidence |
|---|---|
| Decision table | Required affected/unaffected/both streams, pending acknowledged/unacknowledged, missing/changed durable binding and malformed loss row. |
| Boundary values | Singleton loss at included and excluded request endpoints, equal start/end, overlapping interval extension. |
| MC/DC | No new compound Boolean decision; each independently accumulated trust failure (pending, binding, malformed interval) has its own case. |
| Property | Seed 3145 generates loss ranges and point queries; only the affected required stream is incomplete exactly when the point lies in its inclusive loss interval. |
| Mutation | `tests/v3/mutation_read_stream_queue_losses.py` killed 4/4 selected mutants: trust pending loss, ignore binding mismatch, exclude the lost instant and permit a read outside a transaction. |

Focused suite: 14 passed. Full V3, mypy, Ruff and diff check are recorded in
the following checkpoint. No live HA or hardware test ran. Durable loss-row
pruning and complete historical-read assembly are later A3 blocks; the
current reader validates every row for a required stream rather than claiming
a bounded all-history scan.
