# Isolated V3 Home Assistant lab

The pinned local image is Home Assistant 2026.11.2 (Python 3.14.10), the version of the home
installation since 2026-11-17; keep the lab on the home version. This Compose project uses
port 18823 and its own `config` directory. It does not use the V2 test instance.

Run `docker compose -f tests/v3/live_ha/compose.yaml up -d`, then inspect
`docker compose -f tests/v3/live_ha/compose.yaml logs homeassistant`.
Heima starts from its config entry (Settings → Devices & services → Add integration →
Heima); `lab_session.py` adds the entry through the config flow after it creates the
temporary admin. The V3 bootstrap opens `/config/heima_v3.sqlite3` durably. The database and HA-generated configuration
remain ignored. The test-only `heima_v3_lab` component checks state, attribute and
missing-entity reads against the real HA State registry, then writes the log marker
`HEIMA_V3_LAB_BINDING_READER_PASS`. It creates two disposable probe sensors.
It also stages a quantitative state input against the actual HA State unit,
decodes `20.5 °C`, then changes the unit to `°F` and verifies the reader refuses
the raw `68` before interpretation. That check writes
`HEIMA_V3_LAB_NUMERIC_UNIT_GATE_PASS`.
The current B1 Sensor reader also checks the actual HA State `last_reported`,
canonical numeric bounds and source-unit drift and writes
`HEIMA_V3_LAB_SENSOR_ASSESSMENT_PASS`.
It also constructs one source-stamped `HouseFact` from a real HA State through
the B1 admission bridge and writes `HEIMA_V3_LAB_SENSOR_FACT_PASS`. The probe
uses an ephemeral candidate generation and grants no active-manifest or
complete-cycle authority.
The Heima integration registers the I1 websocket commands for first-start
configuration. For the I1 acceptance run, create two users on this isolated HA
instance: `heima-lab-admin` with the HA administrator flag and `heima-lab-user`
without it. Create a long-lived access token for each user in its HA profile.
Pass them to `i1_websocket_acceptance.py` only as
`HEIMA_V3_LAB_ADMIN_TOKEN` and `HEIMA_V3_LAB_USER_TOKEN` environment variables.
Run the script inside this container with `HEIMA_V3_LAB_PHASE=before_restart`,
restart this container, then run `after_restart` and `cleanup` in that order.
`cleanup` revokes the dedicated users' tokens and checks that both access tokens
are rejected. Keep tokens and any local token files out of Git and logs. The
first phase expects a fresh Heima V3 SQLite database; it checks the null base,
admin gate, preview, apply, rejection paths and active objects. The second
phase checks the same generation and objects after restart.

To stop the lab, run `docker compose -f tests/v3/live_ha/compose.yaml stop`.
Do not reuse the V2 instance or its data for V3 validation.
