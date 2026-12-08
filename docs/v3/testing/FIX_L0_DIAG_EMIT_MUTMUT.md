# FIX-L0-DIAG-EMIT — mutmut limitation

**Date:** 2026-12-08. **Base:** `821ee448` plus uncommitted slice. **Rule:** C-08, C-09.

## What happened

Scoped run on the changed functions (`persistence_health`, `health_projection`, retention
watermark settlements, `HAActiveCycle._observe_clock`, `_on_writer_outcome`,
`_publish_health_diagnostics`, diagnostics `_write_outcomes`). No mutant was checked:
mutmut's stats collection stops at the first failing test.

1. A stale `mutants/` tree failed one test. It was removed.
2. The fresh tree could not import `custom_components/heima/diagnostics.py`: it was
   missing from `[tool.mutmut] also_copy`. Added in this slice.
3. Inside the fresh `mutants/` tree, three active-cycle integration tests fail, without
   any mutant active (plain pytest in `mutants/`):
   `test_recovery_baseline_waits_for_space_without_new_queue_loss`,
   `test_failed_active_batch_retries_all_cycles_in_one_write` (4 batch writes instead of 3),
   `test_next_cycle_runs_while_failed_global_closure_is_pending`.
   In the normal tree the same file passes (93/93) and the full gate passes. One of them
   passes alone inside `mutants/`. Cause not diagnosed; candidates: the tests monkeypatch
   `QueueAttemptBatchWrite.__call__`, which the mutmut trampoline wraps.

## Substitute evidence (C-09 a)

Parametrized MC/DC rows for the three compound decisions:
`test_continuity_metadata_unknown_mcdc`, `test_queue_overflow_mcdc`
(`tests/v3/adapters/ha/test_active_cycle.py`), `test_write_failing_mcdc`
(`tests/v3/runtime/test_health_projection.py`). Scenario tests CA4-236 S1–S10, S12, S13, S15.

## Open item

Diagnose the `mutants/` failures before the next slice that needs C-08 on
`active_cycle.py`; excluding tests one by one was stopped after the third.
