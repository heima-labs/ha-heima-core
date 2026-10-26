# C1 in-process continuity snapshot

Planning source: clean `b74eb49b`, Layer 0 §§4.1/4.4. This block supplies an explicit
process-local gap inventory for the existing `HistoryContinuityEvidence` port.
Its trusted caller establishes the first completed fresh HA intake and reports
every process/stream boundary and matched durable acknowledgement. A missing
fresh intake or any pending boundary makes the relevant scope untrustworthy.
Snapshots preserve exact gap extents; an open or future-closed gap is clipped
at the requested barrier with that barrier included. A failed or lost metadata
boundary permanently invalidates the affected scope for this owner lifetime.
The module does not claim source-health validation, durable settlement authority,
gap-source wiring or a bounded pruning policy. Those are required before using
this owner as an exhaustive runtime continuity source.

## Five-method test evidence

- **Decision table:** no fresh intake → process trust false; fresh intake with
  no gaps → true; open/pending process gap → process false; pending stream gap
  → only that stream false; acknowledged closed gap → trust true with the gap
  retained; explicitly invalidated scope → false after acknowledgement.
  `test_no_fresh_intake_*`, `test_open_and_pending_*`,
  `test_stream_gap_*`, `test_unknown_metadata_*` exercise these rows.
- **Boundary values:** snapshot before first intake rejected, gap opening exactly
  at the snapshot barrier included, future opening absent, future closure clipped
  inclusively, backward closure rejected. Empty stream inventory is allowed.
  Tests `test_future_opening_*`, `test_closed_later_*`, `test_duplicate_boundary_*`.
- **MC/DC:** process trust is `metadata_valid AND intake_established`: the no-intake
  and invalidation cases independently change the result against a clean intake.
  A scoped trust outcome is `scope_valid AND no_pending_boundary`: invalidated
  acknowledged stream and valid pending stream independently change its result.
- **Property testing:** Hypothesis generates opening and duration including zero;
  a closed pending boundary never yields trusted process metadata, while a matched
  acknowledgement restores trust. Seed 3145, 50 examples.
- **Mutation testing:** isolated `tests/v3/mutation_in_process_continuity.py`
  killed four selected mutants: ignored intake, ignored pending process,
  ignored pending stream, and dropped the clipped barrier endpoint. No selected
  survivor.

Focused: `.venv-v3/bin/python -m pytest -q -c pytest-v3.ini
tests/v3/runtime/test_in_process_continuity.py --hypothesis-seed=3145` → 9 passed.
Full V3: `.venv-v3/bin/python -m pytest -q -c pytest-v3.ini tests/v3
--hypothesis-seed=3145` → 4,352 passed. Ruff lint/format on three changed
Python files, mypy on the new source, and `git diff --check` passed.
No live Home Assistant test, planning edit, push or merge.
