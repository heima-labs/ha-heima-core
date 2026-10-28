# C1 HA solar pair read

Layer 2 §3.6 requires the two core Sun attribute Sensors to read one frozen HA state snapshot. `HASensorReader.assess_solar_pair` validates their reserved identities and paths before touching HA, gets `sun.sun` exactly once, copies its current attributes and report timestamp, then evaluates each value through the existing Sensor availability/age/bounds path. One bad or missing attribute does not suppress the other; neither uses old state. This is an adapter capability, not yet the composed cycle ingress.

## Five methods

- **Decision table:** valid Sun state makes both available; missing/unknown/unavailable state makes both unavailable; one invalid/missing attribute affects only that fact; wrong reserved path rejects before HA access. Tests in `test_solar_pair_reader.py`.
- **BVA:** 1799, 1800 and 1801 seconds after `last_reported` produce the expected inclusive age result for both Sensors. The angle value limits are exercised in `test_core_solar_sensors.py`.
- **MC/DC:** state present/readable, elevation attribute present/valid and azimuth attribute present/valid independently change their corresponding availability while the other relevant conditions stay valid. The reserved-path guard varies the azimuth path alone.
- **Property:** Hypothesis generates valid elevation and azimuth degree pairs, seed 3145. Both canonical values derive from the same one-call snapshot and match degree-to-radian conversion.
- **Mutation:** `tests/v3/mutation_solar_pair_reader.py` verifies an isolated green baseline and kills double HA read, dropped captured attributes, missing report time and accepted wrong path. No selected survivor.

## Verification

- Focused: 10 passed.
- Full V3 suite: 4,703 passed, seed 3145.
- Ruff lint/format: passed (703 files); mypy: passed on 260 V3 sources; `git diff --check`: passed.
- Live HA: not run. Composed cycle wiring, HA observer-location fingerprint and fresh-intake provenance remain open.
