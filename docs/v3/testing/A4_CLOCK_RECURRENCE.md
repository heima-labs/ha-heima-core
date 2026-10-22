# A4 system clock recurrence — 2026-10-22

Planning `23d3e9d`, Layer 0 §§3.5/4.4 and A4 plan. The existing
`IntervalRecurrences` scheduler installs one system-owned 60-second entry.
`HAClockGapRecurrence` performs the periodic `TimingClock` comparison on its
callback and drains the resulting clock boundaries asynchronously through
the matched `ClockGapOwner`/SQLite worker. `Layer01CycleRunner` hands every
cycle tick to the same gap owner, so a gap detected between cycles can end
at the first qualifying cycle. A recurrence tick never declares a durable
watermark or a complete producer inventory on its own; this same standing
entry is the place for the later accounted-watermark extension.

Decision table: ordinary tick → comparison and no SQL; correction → opening
intent and background write; next cycle → closing intent; failed SQL → keep
pending and retry on the next tick; two ticks while the worker is active →
one worker task; close → cancel this one registration and wait for the active
task. The scheduled delay is exactly 60 seconds. Tests cover an opening,
later closing, rollback, retry and held worker. For the task-start decision
`task is None or task.done()`, initial, completed and still-running states
exercise both independent conditions (MC/DC). Hypothesis varies the number
of ordinary ticks and checks that no gap is invented and only one standing
entry is re-armed. Four recurrence mutants and the added runner handoff
mutant were killed.

Focused recurrence and runner: 11 passed. Full V3 suite: 3,051 passed with
`PYTHONHASHSEED=3145`. Mypy: 107 V3 source files. Ruff lint/format and
`git diff --check` passed. No live HA or process-kill test ran in this block.
