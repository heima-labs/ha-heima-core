# C1 HA solar observer location identity

The HA adapter now captures latitude, longitude and elevation from one HA configuration object and hashes their canonical numeric values. These are the three fields used by [Home Assistant's Sun observer helper](https://raw.githubusercontent.com/home-assistant/core/dev/homeassistant/helpers/sun.py). Numeric aliases, including signed zero, have one identity. The result fits the candidate snapshot's `solar_observer_location_fingerprint` field. This slice does not install a generation or check location drift during a live cycle.

## Five methods

- **Decision table:** valid and invalid type, boolean, nonfinite and out-of-range values on each of the three fields; all valid fields yield a SHA-256 identity.
- **BVA:** inclusive latitude `[-90, 90]` and longitude `[-180, 180]` endpoints, with just-outside values rejected.
- **MC/DC:** changing latitude, longitude or elevation alone changes the fingerprint; invalidity of each field alone rejects capture.
- **Property:** Hypothesis generates finite locations and verifies deterministic fingerprints, seed 3145. Integer/float and signed-zero aliases are explicitly equal.
- **Mutation:** `tests/v3/mutation_solar_observer_location.py` isolates a green baseline and kills dropped latitude, dropped elevation and relaxed latitude bounds.

## Verification

- Focused: 14 passed.
- Full V3 suite: 4,737 passed, seed 3145.
- Ruff lint/format: passed (710 files); mypy: passed on 262 V3 sources; `git diff --check`: passed.
- Live HA and composed cycle: not run. The composed snapshot owner still must call this adapter and compare the active location before Sun fact admission.
