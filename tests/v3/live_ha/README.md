# Isolated V3 Home Assistant lab

The pinned local image is Home Assistant 2026.6.3. This Compose project uses
port 18823 and its own `config` directory. It does not use the V2 test instance.

Run `docker compose -f tests/v3/live_ha/compose.yaml up -d`, then inspect
`docker compose -f tests/v3/live_ha/compose.yaml logs homeassistant`.
Home Assistant loads `heima:` from `configuration.yaml`; the V3 bootstrap opens
`/config/heima_v3.sqlite3` durably. The database and HA-generated configuration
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
The Heima integration itself exposes no entities or commands and does not close
the interruption: generation and intake ownership are pending.

To stop the lab, run `docker compose -f tests/v3/live_ha/compose.yaml stop`.
Do not reuse the V2 instance or its data for V3 validation.
