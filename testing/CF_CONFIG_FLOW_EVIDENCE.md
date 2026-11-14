# CF — minimal config flow (2026-11-14)

Plan item CF (`DEVELOPMENT_PLAN.md`, approved 2026-11-04). Spec: Layer 8 §2 (L8-C1) and §11
("The config flow creates the integration only"); V2 cutover per Layer 2 §1.1 (nothing
imported). Implemented by Claude while Codex is unavailable. No CA4 row changes.

## Change

- `custom_components/heima/config_flow.py` (new): `async_step_user` shows one confirmation form,
  then creates the entry `Heima` with empty data. No options, no import step.
- `manifest.json`: `config_flow: true`, `single_config_entry: true` (HA refuses a second entry
  with `single_instance_allowed`).
- `__init__.py`: `async_setup(hass, config)` became `async_setup_entry(hass, entry)`; platforms
  load through `hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)` instead of
  YAML discovery. Startup body otherwise unchanged.
- `binary_sensor.py`, `sensor.py`: `async_setup_platform` became `async_setup_entry`; same body.
  Entity unique ids unchanged.
- `strings.json`, `translations/en.json`, `translations/it.json`: `config` block (user step,
  single-instance abort).
- Removed the empty untracked leftover directory `custom_components/heima/config_flow_steps/`.
- Lab: `tests/v3/live_ha/config/configuration.yaml` no longer has `heima:`; `lab_session.py`
  adds the entry through the REST config flow with the temporary admin token after role
  assignment (an existing entry, `single_instance_allowed`, is accepted); README updated.

## Implementation choice (not a spec decision)

No `async_unload_entry`. Stop stays on `EVENT_HOMEASSISTANT_STOP`, as before CF. HA cannot
unregister websocket commands or static paths, so reload would need a separate design. Effect:
removing the entry leaves the runtime running until HA restarts (HA reports restart required).

## Tests

- `tests/v3/adapters/ha/test_config_flow.py` (new, 5 tests): confirm-then-create with empty
  data, handler domain, manifest flags, config texts in the three files.
- `tests/v3/adapters/ha/test_session_websocket.py`: calls `async_setup_entry` and asserts the
  platform forward `(entry, ("binary_sensor", "sensor"))`.
- Not unit-tested: the platform `async_setup_entry` functions (HA is not installed in the test
  venv; as before, they are covered only in the lab). `lab_session._add_heima` was not run:
  running `lab_session` creates temporary users, which needs developer approval.

## Gates

Full V3: 5,447 passed; Ruff format and check passed; mypy passed (319 files); economy and diff
check passed. No CA4 coverage ids for this slice. No C-08 mutmut run: the changed lines are
HA wiring and a two-branch flow, both directly asserted.

## Lab 18824 (`heima-v3-i6e`)

Component synced; `heima:` removed from its `configuration.yaml` (backup
`configuration.yaml.pre-cf-1114` in the lab config directory); existing database kept. After
restart without an entry Heima did not load (`/heima_static/heima-panel-v3.js` 404). The
developer added the integration through Settings → Devices & services and confirmed the result.
Afterwards: one `heima` entry, title `Heima`, data `{}`; panel script 200; no Heima errors in the
log (only the existing Person diagnostic `no_tracked_resident ('stefano',)`).
