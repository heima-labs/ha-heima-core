# A4 HA historical read boundary — 2026-10-22

Planning `23d3e9d`, Layer 0 §§4.1/4.4, Layer 2 §3.2 and Layer 3's
slow-path history consumer. A3's `ReadHistoricalResult` remains the one
transaction owner. This block exposes it asynchronously through the existing
serialized SQLite worker and replaces the caller's process reader with the
current matched startup gate projection. Other partial readers remain the
active producer inventory/acknowledgement owner's responsibility; this block
does not claim that inventory has been wired yet.

Decision table (inputs → outcome):

| Staged read | Process trust | Worker result | Outcome |
|---|---|---|---|
| valid | true, startup gap open | success | incomplete from current gate |
| valid | false | success | continuity metadata unknown |
| invalid type | either | no dispatch | `TypeError` |
| valid | either | SQL failure | settled, error with cause |
| valid | either | cancelled waiter | wait for settlement, re-raise cancellation |
| valid | either | explicit retry after failure | new worker attempt |

Boundary tests cover an unresolved startup gap, both boolean trust values,
invalid non-boolean inputs, a failed read, a cancelled read, and explicit
retry. There is no numeric threshold in this adapter. The changed conditions
are separate type guards and worker outcomes; it introduces no compound
Boolean decision requiring MC/DC pairs. The Hypothesis property varies the
caller's claimed process coverage and asserts that it cannot change the HA
result. Three targeted semantic mutants were killed: trusting caller process
proof, abandoning a cancelled worker, and dropping explicit retry.

Focused historical owner: 12 passed. Full V3 suite: 3,019 passed with
`PYTHONHASHSEED=3145`. Mypy: 103 V3 source files. Ruff lint/format and
`git diff --check` passed. No live HA or hardware test ran; those require
the remaining A4 coordinator and an isolated V3 HA test instance.
