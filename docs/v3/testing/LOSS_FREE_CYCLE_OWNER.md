# Fact-only loss-free cycle write — 2026-10-19

Authority: planning Layer 0 §§4.1, 4.4 and 4.6, and Layer 1 fact immutability.
`LossFreeCycleOwner` is a narrow, synchronous coordinator-side bridge: each
already accepted `AcceptedStateTransition` becomes one prepared state fact,
one append accounting item and one bounded queue admission without an `await`.
It requires the coordinator's completed final append boundary, leases the
identical queue references and writes facts plus marker via the serialized
SQLite worker. `AccountingInventory` checks exact membership before COMMIT;
the queue is acknowledged only after matched settlement. Failed or uncertain
writes retain the same references for explicit exact replay.

The owner refuses overflow, existing loss markers, foreign queue prefixes,
missing append positions and independent obligations that it cannot write.
It now accepts a genuinely completed cycle with zero fact appends, recording
one accounted `CycleCommitMarker` through the same matched SQLite worker.
It now also accepts an event fact already prepared by its producer, preserving
every occurrence; see `A1_EVENT_BATCH.md`. It does
not own source/generation authority, HA intake, event-family deduplication,
independent audits, durability
watermark, baseline validity, historical completeness or gap closure. It is
not yet connected to HA and cannot be used alone as the full runtime owner.

| Scenario | Expected result | Test |
| --- | --- | --- |
| 1–4 accepted state appends, no loss | Exact fact rows plus one marker; queue ack after COMMIT | `test_completed_cycle_writes_exact_fact_prefix_and_marker` |
| SQLite lock before COMMIT | Pending queue/accounting refs remain; explicit retry succeeds | `test_locked_sqlite_retains_original_queue_and_accounting_for_explicit_retry` |
| COMMIT succeeds, receipt lost | Replay produces one fact/marker; only retry settles refs | `test_post_commit_lost_receipt_replays_exact_cycle_once` |
| Capacity below fact size or prior global marker | Refuse fact-only completion; no marker written | Capacity and global-loss tests |
| Empty cycle without a completed boundary, or unregistered final ordinal | No completion proof | Unsealed and missing-append tests |
| Completed empty cycle, no loss | Marker and accounting item commit atomically | Empty-cycle test |

Subsequent evidence for the empty-cycle extension is in
`A1_EMPTY_CYCLE_MARKER.md`; the counts below describe the original fact-only
slice, before that extension.

**Five methods.** The table covers the distinct decisions. Boundary tests use
queue capacity at fact size minus one, exactly at it, and plus one, in addition
to zero versus one append and the last missing ordinal. For MC/DC, unsealed,
already dispatched and committed states independently refuse dispatch; a
global loss marker changes sealing while the same fact queue remains present.
The queue's `retained=False`/discarded-result combination is constrained by
its contract, so there is no fabricated independent case. Hypothesis varies
the valid cycle length from one to four and requires exactly that many durable
rows and one marker (seed 3145). Three targeted source mutations bypass
overflow, ignore an existing loss marker, and skip queue acknowledgement;
each caused a pytest assertion failure under the corrected mutation gate.

This block does not establish producer completeness. The process interruption
in the isolated HA lab remains open; no live HA restart or process kill was
performed for this test-only bridge. The next implementation must durably
account overflow, independent audits and continuity before any historical
completeness or orderly-stop proof can use its receipts.
