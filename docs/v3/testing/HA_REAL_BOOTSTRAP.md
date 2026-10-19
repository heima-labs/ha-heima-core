# V3 Home Assistant bootstrap evidence — 2026-10-18

Scope: Layer 0 §4.4 process interruption opening at real HA startup, plus a
test-only read of real HA `State` objects through the existing binding adapter.
The Layer 0 §4.7 composed generation and Layer 2 Sensor registry are absent;
therefore this slice does not attempt fresh-intake closure or claim Layer 0/1
completion.

The isolated lab is `tests/v3/live_ha/compose.yaml`, HA 2026.6.3 at port 18823,
with its own ignored config/database. No V2 instance or data was used. The
component declares its pinned `rfc8785==0.1.4` dependency in HA's manifest.
An initial live load failed because that declaration was missing; after the
fix, HA installed it, loaded the component, and created one open interruption
row `(1, NULL, NULL, 1)` in `process_interruptions_v1`. Restarting the lab reused
the same row. The lab probe logged
`HEIMA_V3_LAB_BINDING_READER_PASS real_state_attribute_missing`, exercising
fresh reads of a real HA state and attribute and an absent entity. The HA HTTP
endpoint returned 302. The live probe does not establish source health or an
active generation.

Five-method evidence:

- Decision table: fresh writable DB opens one gap; repeated unclean startup
  reuses it; unwritable path refuses startup; cancellation during schema COMMIT
  waits for the worker and opens no gap. All four rows have tests.
- Boundary values: zero prior interruption rows and exactly one existing open
  row are exercised. An absent parent directory is the path-failure boundary.
- MC/DC: the new startup decisions each contain one atomic condition; there is
  no compound Boolean decision to decompose.
- Property: Hypothesis generates 1–5 unclean restarts and requires one stable
  interruption ID and one database row.
- Mutation: `tests/v3/mutation_ha_startup.py` killed 2 of 2 targeted mutants:
  omitted process schema and skipped matched gate settlement.

Validation: `pytest -c pytest-v3.ini --hypothesis-seed=3145 -q tests/v3`:
2,456 passed. Ruff lint/format on changed Python, mypy on 67 component sources,
and `git diff --check` passed. No historical read, shutdown drain, composed
generation, current-cycle intake or durable closure was exercised live.

## Follow-up: prepare cycle-fact storage at startup (2026-10-19)

The HA startup schema transaction now includes the existing
`cycle_facts_v1` and `cycle_commit_markers_v1` tables. A fresh-start regression
failed before the change because neither table existed. This creates no cycle,
fact, active manifest, intake or gap closure; it prepares the storage boundary
needed before the Layer-0 cycle persistence owner can write facts.

- **Decision table:** fresh DB creates both tables and opens one gap; restart
  with either table missing repairs it while preserving that open gap; a schema
  exception after table creation rolls the transaction back and opens no gap.
- **Boundary:** zero cycle rows on a fresh DB, one table missing at a time,
  and 1–5 unclean restarts covered by the existing Hypothesis property.
- **MC/DC:** each added required-table membership independently changes the
  schema-completeness decision; the two missing-table cases hold the remaining
  required tables present. Success versus injected failure changes the
  interruption-opening path.
- **Property:** the existing generated restart test preserves one interruption
  row across 1–5 starts, now with the cycle tables in every startup schema.
- **Mutation:** `mutation_ha_startup.py` adds a third mutant omitting cycle
  schema preparation; it and the two existing mutants cause pytest test
  failures under the corrected mutation gate.

Focused startup tests: 10 passed. Final full-suite and static gate results are
recorded in `WORKING_CONTEXT.md`. No live HA restart was run for this follow-up.

## Follow-up: remaining Layer-0 continuity tables (2026-10-19)

The same startup transaction now prepares the already implemented clock-gap,
stream/global queue loss, global closure and state-baseline tables. A fresh
startup regression first failed with all six absent. Each table is included in
the schema-completeness check, and a parameterized restart test drops each one
independently, then verifies repair without closing the process gap. The
existing post-prepare exception test still verifies rollback of the entire
schema transaction. This is storage readiness only: no loss marker, baseline,
clock gap or closure is fabricated.

The decision table is fresh/complete/one table missing/schema failure. The
missing-table parameterization supplies the independent membership conditions
for MC/DC; empty rows and one omitted table are the boundaries. The generated
1–5 restart property exercises the expanded schema. Two new mutations omit
loss-stream and baseline preparation; both must fail the fresh-start test
under the corrected mutation classifier. Full gates are in `WORKING_CONTEXT.md`.
