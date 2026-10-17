# CA4-117 matched close/open sequence

Planning source: Layer 0 §§4.4, 4.6 at `9b93c16` and CA4-117. This slice
connects the prior queue append cut to the existing closure SQL and one SQLite
writer host. It does not create a live HA lifecycle adapter.

`GlobalClosureSequence` first composes the SQL close from one complete intake and
`FullCycleAppendSnapshot`. Only after that proof succeeds does it cut the **same**
completed boundary in `FactRetryQueue`. It dispatches the exact closure operation
through `SQLiteWriterHost`. A failed or uncertain completion leaves the queue cut
in place, so retry uses the same closure receipt. A successful COMMIT or exact
replay releases the old cut. A later loss is then persisted by a marker-only
opening request under one stable new epoch ID; facts remain unleaseable until
that request has a matched successful completion. If the marker grows during
the opening write, the same ID is written again with the newer marker before
facts can lease.

The sequence trusts producer completeness, matched accounting membership and
the original durable epoch ID supplied by its caller. The current fact queue
does not itself own independent audit/continuity admission. This slice does not
yet register a new loss as an accounting obligation, advance the watermark,
open a durable process interruption on startup, expose coverage or wire HA.
The database-reopen test checks the crash window's durable facts and old
watermark; it does **not** claim that a startup interruption is implemented.

## Five-method evidence

| Technique | Evidence |
|---|---|
| Decision table | Valid/incomplete snapshot; close success/rollback/post-COMMIT lost ack; no new loss/new loss; opening in flight/settled; unchanged/grown marker; stable/changed epoch ID. Covered by `test_sequence_*` and `test_reopened_database_keeps_watermark_behind_unopened_later_loss`. |
| Boundary value analysis | Zero-append completed boundary from `proof()`, one pending append from `proof(with_pending=True)`; close result `True` and exact replay `False`; loss at later cycle 11 and extension at cycle 12. The reopened database shows a watermark at instant 4, closure at cycle 6 and loss at instant 11. |
| MC/DC | The three independent eligibility conditions (`inventory_complete`, no pending item, no producer blocker) are varied in `test_sequence_cuts_only_a_complete_unblocked_accounted_prefix`. `dispatch_new_opening` independently rejects an unsettled close, the old epoch ID, a changed new ID and an active opening; `test_sequence_binds_accounted_cut_to_exact_close_then_open` exercises those states. |
| Property-based testing | Hypothesis generates all Boolean combinations of inventory completeness, pending append and producer blocker with seed 3145. The invariant is that a queue cut exists only when the complete-prefix proof is eligible; failed composition leaves the queue untouched. |
| Mutation testing | `tests/v3/mutation_global_closure_sequence.py` runs four isolated mutants: omitting the cut, accepting a failed close, allowing a changed new ID and skipping opening acknowledgement. All four were killed. |

The regression test initially failed at collection because the sequence module
did not exist. Focused sequence/reopen tests: 7 passed. Full V3 suite:
2,372 passed with seed 3145. Ruff lint/format and mypy passed. No HA or
hardware test ran.
