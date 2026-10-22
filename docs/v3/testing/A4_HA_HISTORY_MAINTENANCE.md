# A4 HA history maintenance boundary — 2026-10-22

Against clean planning `23d3e9d`, Layer 0 §§4.3/4.4 and the A3
`MaintainHistory` contract, this block runs staged time, count, global and
metadata maintenance in one transaction on the dedicated HA SQLite worker.
The staged operation checks its exact durable stream inventory. The adapter
reports a durable write only when at least one record or marker was deleted;
storage pressure remains in the typed result for diagnostics. Scheduling and
live inventory ownership are subsequent A4 work.

Decision table: valid exact inventory plus deletions → committed write;
valid exact inventory with zero deletions → no write outcome; mismatched
inventory → rollback/error; cancelled waiter → settle worker before
re-raising; failed writer → only an explicit retry may reopen it. Invalid
operation and non-boolean retry input fail before dispatch.

Boundary tests cover zero, one and several retained records, exact versus
missing durable bindings, no-op maintenance, failed/retried writes and
cancellation. The changed adapter has separate type and outcome guards, no
compound Boolean policy decision for MC/DC. A Hypothesis property checks
that generated histories retain at most the single latest state. Three
targeted mutants were killed: treating an all-zero per-type result as a
write, abandoning a cancelled worker, and dropping explicit retry.

Focused adapter: 4 passed. Full V3 suite: 3,023 passed with
`PYTHONHASHSEED=3145`. Mypy: 103 V3 source files. Ruff lint/format and
`git diff --check` passed. No live HA or hardware test ran.
