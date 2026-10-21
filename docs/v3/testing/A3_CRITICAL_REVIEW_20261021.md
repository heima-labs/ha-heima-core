# A3 critical review — 2026-10-21

Reviewed implementation `b8d2efe` against clean planning `23d3e9d`,
Layer 0 §§4.0–4.4/4.6 and the Layer 1 instant/HouseFact and Layer 2
source-age dependencies. Inspected the historical read composition,
partial coverage readers, retention maintenance, startup schema, durable
watermark owner and their focused tests. The review used the actual current
planning worktree, not this branch's older copied specifications.

| Contract risk | Evidence and conclusion |
|---|---|
| False complete observation | `ReadHistoricalResult` now requires the accounted watermark, current and past process interruptions, clock gaps, ordinary/global queue loss, source-age gaps and unavailable state records in one SQLite transaction. A missing or pending proof is unknown. The missing-watermark defect was reproduced and fixed in `b8d2efe`. |
| Historical state reconstruction | The selector retrieves the latest committed at-or-before-start state and ordered later changes. An unavailable latest value cannot fall back to an older available value. Missing predecessor truncates retention and makes source availability unknown. |
| Retention independence | The 14-day-or-longer type floor, 50,000-record type ceiling and 512 MiB fact-store watermark remain separate. Latest state is protected; early eviction markers are stream-scoped. The typed result reports retention independently of observation. |
| Overflow recovery across epochs | Each state key needs an acknowledged post-invalidation seed. The historical ledger survives fact retention only with durable pruning evidence, and a later valid seed ends an earlier unseeded gap. Both defects were reproduced and fixed in `d50c5e2` and `c755637`. |
| Metadata lifetime | Closed source-age gaps carry a durable pruning floor, so an older read becomes unknown after deletion. Early-pruning markers expire only after applied time pruning subsumes them. Superseded historical seed references expire only beyond every staged supported window. |
| Atomic maintenance and staging | `MaintainHistory` applies time, count, global and metadata passes in one writer transaction; a late failure rolls back earlier deletion. HA startup now stages every A3 table and the expression index. The missing-startup-schema defect was reproduced and fixed in `876e125`. |

**Review result:** no remaining concrete mismatch was found in the A3
storage/history mechanism after those corrections. A3 can close as the
mechanism dependency for A4. This is not an end-to-end HA history claim:
the A4 adapter still has to schedule the 60-second watermark recurrence and
background maintenance, feed the exact active binding/retention inventory,
publish source-age boundaries on the ordinary end-of-cycle path, supply
matched pending-write and producer-blocker evidence, expose bounded history
reads off the evaluation path, and map count/storage-pressure results to
diagnostics. Live HA, process-kill and slower-hardware measurements remain
for that integration phase; the earlier accepted mass-eviction limitation is
unchanged.

The last code gate at `b8d2efe` ran the full V3 suite with
`PYTHONHASHSEED=3145`: **3,014 passed**. Mypy checked 103 V3 source files;
Ruff lint/format and `git diff --check` passed. This documentation-only
review did not rerun runtime tests or perform live HA/hardware testing.
No push or merge.
