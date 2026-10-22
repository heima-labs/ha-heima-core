# A4 clock and watermark recurrence — 2026-10-22

Planning `23d3e9d`, Layer 0 §§4.1/4.4 and A4 plan. The standing 60-second
recurrence first settles clock-gap boundaries and then asks the shared
`ContinuityWatermarkOwner` to write an accounted observation boundary. Both
owners must use the same `AccountingInventory` and serialized SQLite host.
The producer accounting port returns an explicit state; the provided
`no_active_producer_inventory` implementation always leaves it incomplete
until a validated active producer owner exists in B1/C3/D1. A clock tick
alone never establishes that proof.

Decision table: incomplete producer inventory → no watermark; complete empty
period → watermark; pending audit → no watermark until matched SQL receipt;
clock correction → opening boundary committed before watermark; failed
watermark → retry original instant on next tick before a later observation.
The existing held-worker test covers overlapping ticks with one task.
Boolean inventory state and optional producer blocker are validated at the
port; the underlying A3 accounting-owner decision tests cover blocker
boundaries and durable prefix composition. Hypothesis tests vary ordinary
tick counts. Eight semantic mutants were killed, including false producer
completeness, skipped gap work and forgotten watermark retry.

Focused recurrence: 9 passed. Full V3 suite: 3,056 passed with
`PYTHONHASHSEED=3145`. Mypy: 107 V3 source files. Ruff lint/format and
`git diff --check` passed. This block provides the recurrence mechanism;
it does not claim a live producer inventory or HA process integration.
