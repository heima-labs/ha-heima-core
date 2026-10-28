# C1 Layer-2 Sensor source registrations

`layer2_sensor_registrations` now derives every fixed Sensor source registration from one validated Layer-2 candidate. Each exact state claim carries `kind="sensor"`, stable `sensor_id` and that Sensor's resolved execution fingerprint. It covers administrative, core Person and generated Sun Sensors without reading HA. These records are a typed input to the later complete Layer-2/4 producer assembly; other Layer-2 owners still need their own registrations.

## Five methods

- **Decision table:** empty candidate returns no Sensor registrations; one ordinary Sensor yields one; solar candidate yields the exact two reserved Sun records.
- **BVA:** zero, one and two Sensor inventories are exercised; the two-item case checks each corresponding claim.
- **MC/DC:** source kind, source ID and configuration fingerprint are each asserted independently; a display name change leaves all three stable while changing the full definition fingerprint.
- **Property:** Hypothesis varies finite Sensor reliability and verifies the registration always tracks the staged execution fingerprint, seed 3145.
- **Mutation:** `tests/v3/mutation_layer2_sensor_registrations.py` isolated baseline and killed wrong source kind, wrong source ID and missing execution identity.

## Verification

- Focused: 4 passed.
- Full V3 suite: 4,753 passed, seed 3145.
- Ruff lint/format: passed (716 files); mypy: passed on 264 V3 sources; `git diff --check`: passed.
- Composed activation and live HA: not run.
