# R1d staging error evidence

Scope (Claude): `successor_change_set.py`, `adapters/ha/change_set_snapshot.py`, the
`validate_edit` and preview adapters, `staging_error.StaleChangeSetBase`.

- Successor decoding raises `StagingFailure` at every check. Edit-level failures are bound to
  their edit (`/object_kind`, `/operation`, `/object_id`, `/expected_fingerprint`, `/payload`,
  order `duplicate` on the offending edit); change-set-level failures stay unbound and the
  adapters answer `invalid_format`, as before.
- A stale base raises `StaleChangeSetBase`; both adapters answer the existing websocket error
  `conflict` (the code apply already uses), so the panel rebases (§6.4). No new code.
- HA Person snapshot failures are bound to the Person (`unknown_reference`, `/ha_person_id`;
  no path when the HA Person registry is unavailable).
- Guard: `test_every_r1_payload_mutation_fails_typed_and_bound` applies delete/null/int/empty/
  list/dict/bool to every payload pointer of the lab change set's Room, Sensor, Actuator and
  Person edits (more than 300 cases); every failure is a bindable `StagingFailure`.

Mutation (`x_decode_successor_change_set`, `x_snapshot_registry_ha_with_persons`,
`StaleChangeSetBase`): 471 mutants, **431 killed, 40 surviving**: 29 message-only; 8 `cast`
(runtime no-op); 1 `async_get(None)` (the test registry fake ignores its argument; only a real
HA instance distinguishes it); 2 drop `solar_observer_location_fingerprint` whose base value is
`None` without core Sun Sensors (equivalent).

Note for mutation runs: a test file that already exists under `mutants/` is not refreshed when it
changes; copy changed test files into `mutants/tests/` (or remove `mutants/`) before a rerun.

Gates: 5,011 V3 passed; Ruff format/check (`ruff-v3.toml`); mypy (309); economy `--check`;
`git diff --check`.
