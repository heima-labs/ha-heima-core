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
