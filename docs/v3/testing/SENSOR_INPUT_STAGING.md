# Layer-2 Sensor input staging and HA unit gate

Owner: current planning Layer 2 §§2.4, 3.1–3.3, 4 and acceptance criteria §7. This slice combines an already staged read binding and interpretation. It rejects incompatible pairs, requires a staged unit contract for numeric/bucket input, and validates the declared HA state unit during staging. The existing HA binding reader now has a source-check port that runs on the current HA `State` before interpretation. A quantitative source-unit mismatch or missing unit makes the reading unavailable without decoding its raw number.

`StagedSensorInput` is an input-shape candidate, not a complete `Sensor`: it does not validate spatial references, physical evidence semantics, source age, bounds, producer claims or downstream consumers, and does not construct a `HouseFact` or activate a manifest. The source-check port currently returns availability; source-drift diagnostic delivery remains a later owner integration.

## Decision table

| Binding | Interpretation | Unit contract | Staged/live source unit | Outcome |
|---|---|---|---|---|
| State/attribute | Mapping | Absent | N/A | Accepted; prepared mapping result |
| Calendar | Calendar | Absent | N/A | Accepted; only active-window input is decoded |
| State | Numeric/bucket | HA-state authority | Exact expected source unit | Accepted; live mismatch suppresses decoding |
| Attribute | Numeric/bucket | Declared attribute authority | Entity unit metadata irrelevant | Accepted |
| Any incompatible pair or numeric contract absence | Any | Any | Any | Rejected at staging |
| Calendar | Calendar | Absent | Unit expectation supplied | Rejected at staging |

## Five-method evidence

- **Decision tables:** `tests/v3/runtime/test_sensor_input_staging.py` exercises every row, including mapping `default=None` remaining available with a prepared null value.
- **Boundary values:** absent, matching and changed HA unit at staging and at read; missing unit metadata; state versus attribute authority; empty calendar windows; quantitative contract present/absent.
- **MC/DC:** the quantitative/contract presence decision covers all four combinations. The staged unit decision varies declared expectation and observed HA unit independently. The live source gate covers no contract, declared attribute contract, exact HA state unit and mismatched/missing unit.
- **Property:** Hypothesis samples exact, changed, empty, absent and non-string live units; only the exact registered string passes. Seed `3145`.
- **Mutation:** `tests/v3/mutation_sensor_input_staging.py` kills four targeted mutants: accepting calendar/mapping, accepting missing quantitative contract, ignoring live drift, and skipping the HA source check.

## Live isolated HA evidence

The V3-only HA 2026.6.3 lab on port 18823 was restarted on 2026-10-19. Its test-only component staged a `sensor.heima_v3_lab_temperature` read from the actual HA state registry with `20.5 °C`, then changed the same State to `68 °F`. The current-state reader decoded `20.5` once and refused the changed unit before interpretation. The log contains `HEIMA_V3_LAB_NUMERIC_UNIT_GATE_PASS`; the prior state/attribute/missing-entity marker also passed. Read-only inspection found zero composed manifests and the same open process gap `(1, 1)`. No V2 instance or data was touched.
