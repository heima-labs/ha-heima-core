# A3 — one-transaction historical read owner, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §§4.1/4.3/4.4/4.6,
Layer 1 HouseFact/instant and Layer 2 §3.2 source-age rules.
`ReadHistoricalResult` validates that the staged partial readers use the same
bounded request and exact required-stream inventory, including per-type
retention windows. It invokes each reader inside one explicit SQLite
transaction and composes the typed `HistoricalReadResult`. Pending writer
acknowledgement remains explicit input to the partial readers; visible SQL
rows alone cannot certify their settlement. It does not own HA admission,
staging or a worker schedule.

| Technique | Evidence |
|---|---|
| Decision table | Committed event with all proof yields complete; the same event with an unacknowledged clock boundary yields incomplete. |
| Boundary values | The request includes an event at its start/end; an unacknowledged boundary marks the request start. Missing transaction is rejected. |
| MC/DC | Clock acknowledgement changes observation coverage while retention and records remain constant; omitting retention floors changes only retention. |
| Property | Hypothesis seed 3145 varies a committed event instant over the closed request interval; the one-transaction read returns that event with complete coverage. |
| Mutation | `mutation_read_historical_result.py`: 3/3 selected mutants killed (clock omitted, required stream inventory ignored, retention floors omitted). |

Focused suite: 5 passed. Full V3 and static gates: see final checkpoint in
`WORKING_CONTEXT.md` for this block.
