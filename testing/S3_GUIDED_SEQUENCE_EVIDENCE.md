# S3 guided websocket sequence

- Target: isolated HA V3 Docker lab (`tests/v3/live_ha/compose.yaml`), fresh Heima database, temporary administrator and resident. Command: `.venv-v3/bin/python -m tests.v3.live_ha.s3_guided_sequence`.
- Rooms: preview and apply two Rooms; `session` base advances and `objects/get` reads each from the committed generation.
- Devices: preview and apply three Sensors, three Fusion rules and one Actuator (seven definitions total); each object is read from the new generation.
- People and automations: preview and apply one resident Person, one guard profile and two Reactions; each object is read from the new generation.
- Authority: stage the resident in household consent authority, promote `lab_entry_on`, then grant resident consent. All three governance commands return `applied`.
- Rename and removal: preview and apply a Room display-name replacement; `objects/get` returns `Lounge`. Preview and apply removal of the auxiliary Room, Sensor and Fusion; `objects/get` returns `object: null` for each in the new generation.
- The lab session revoked both temporary tokens, removed its users and HA Person, and restored the config byte for byte. The untracked avatar kit was not accessed.
- V3 gates: `bash scripts/v3_gates.sh --coverage-gate CA4-188`: 5,376 pytest passed, Ruff format/check, mypy (312 files), code economy, diff-check and spec coverage passed.
- Test classification: this slice adds an isolated live acceptance probe and changes no production decision, authority or persistence logic. C-08 mutation testing is therefore inapplicable. No new CA4 scenario ID is assigned to S3.
