# A4 clock-gap owner — 2026-10-22

Planning `23d3e9d`, Layer 0 §§3.5/4.4. `ClockGapOwner` records each classified
clock correction as an independent process-local intent and registers its
opening and closing boundaries in the shared accounting inventory. A periodic
correction with no cycle end stays open until the next qualifying cycle tick;
the detection point is never a fabricated historical end. SQL writes run on
the existing serialized worker, and the owner publishes receipts only after
the exact inventory/worker attempt settles successfully. An uncertain or
failed boundary remains pending and retries with the same identity.

Decision table: no correction → no obligation; cycle-start correction →
opening and closing obligations; periodic correction → opening, then closing
after the next qualifying cycle; failed write → pending; matched commit →
receipt; same-bounds independent corrections → distinct ids. Boundary cases
include an open end, a later cycle end, no pending work, active attempt and
replay after rollback. `pending_boundaries_acknowledged` has a two-condition
guard, but a valid active attempt always retains its pending boundary, so
the active-with-empty combination is impossible; the reachable combinations
are tested. Hypothesis varies the number of independent same-bounds gaps and
checks exact durable boundary cardinality. Three semantic mutants were
killed: omit opening, forget periodic end and acknowledge failed SQL.

Focused: 4 passed. Full V3 suite: 3,046 passed with
`PYTHONHASHSEED=3145`. Mypy: 106 V3 source files. Ruff lint/format and
`git diff --check` passed. The HA recurrence still needs to call the owner;
no live HA or process-kill test ran in this block.
