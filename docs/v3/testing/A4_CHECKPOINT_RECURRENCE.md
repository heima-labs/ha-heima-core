# A4 recovery checkpoint recurrence — 2026-10-22

Planning `718d16b`, Layer 0 §§3.1/7.3 and CA4-151. A system-owned
`IntervalRecurrence(Window(60))` now drives the observation-entry checkpoint
owner. Timing supplies the elapsed recurrence; the callback takes a
floor-aware execution reading without advancing the continuity comparison.
A clean tick checks the dirty flag without disk I/O. Dirty work runs on the
existing serialized SQLite worker. A failed exact snapshot stays pending
and is retried before any newer staged values. Overlapping ticks coalesce
under one task; orderly close cancels the recurrence and shields its drain.

This boundary currently covers the observation-entry partition only. It is
not installed by HAStartupRuntime until the complete checkpoint owner can
also persist target and confirmation partitions. Immediate writes on the
specified confirmation/normal transitions remain a separate A4 slice.

Decision table: clean/dirty, prior failed/not failed, and active/idle task
combinations select no I/O, fresh dispatch, exact retry or coalescing.
Boundaries include the 60-second arm, first and next tick, a failed tick and
two ticks while the first SQLite write is held. Paired tests isolate the
dirty, retry and active-task gates. Hypothesis generates pre-tick update
sequences and asserts that only the final staged projection commits. Three
selected mutants target dirty dispatch, exact retry and overlapping task
creation.

Focused tests: 4 passed. Full V3 suite: 3,175 passed with
`PYTHONHASHSEED=3145`; three selected mutants killed; mypy passed 119
sources, Ruff lint/format and `git diff --check` passed. Tests use a real
SQLite worker and fake timer; they are not live HA evidence.
