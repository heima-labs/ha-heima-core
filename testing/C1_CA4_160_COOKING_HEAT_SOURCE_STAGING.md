# C1 CA4-160 cooking heat-source staging

Owner: planning `e1fc0acc`, Layer 2 §3/§9 and CA4-160. Sensor and Fusion staging now apply one reserved-family validator to `appliance.cooking_heat_source_active.<id>`. The suffix equals the stable `sensor_id` or `fusion_id`, the output is at a Room Location and its staged `FactValueContract` is exactly boolean. The unsuffixed base rejects. Exact `(fact_type, Location)` uniqueness continues to be enforced by Sensor/Fusion producer composition; a same-room Sensor/Fusion collision is tested. HA entity rename does not change the fact type.

## Decision table

| Producer output | Result |
| --- | --- |
| Cooktop and oven Sensors, distinct stable ids, same room, boolean | two distinct exact claims |
| Burner aggregate Fusion suffixed by its `fusion_id`, boolean, room | accepted |
| Unsuffixed base or suffix from another producer id | rejected |
| Non-room Location or non-boolean output | rejected |
| Same suffixed output claimed by Sensor and Fusion in one room | rejected by composition |
| Unrelated fact family | unchanged existing staging |

## Five methods

- **Decision table:** `test_cooking_heat_sources_use_distinct_boolean_room_claims`, `test_cooking_heat_fusion_uses_aggregate_id_and_boolean_room_contract`, invalid identity/scope/contract cases and the Sensor/Fusion collision exercise every row.
- **Boundary value analysis:** Base versus one suffixed segment, equal versus different producer id, room versus casa, boolean versus categorical, one versus two same-room producers. The suffix is compared as the complete stable id; HA entity rename preserves it.
- **MC/DC:** The reserved-family selector independently distinguishes base, suffixed family and unrelated names. Within the family, base and suffix mismatch independently reject while valid identity passes; room and boolean guards each independently reject while the other conditions remain valid.
- **Property-based testing:** Twenty seeded Hypothesis examples sample stable Sensor ids and assert that changing the HA entity name preserves exact claim inventory for each valid suffixed output.
- **Mutation testing:** `.venv-v3/bin/python tests/v3/mutation_cooking_heat_source_staging.py` runs in an isolated copied tree. Three selected mutants disabling stable suffix, Room scope and boolean contract checks were killed. No selected mutant survived.

## Verification

- Regression first: an unsuffixed Sensor test failed because staging did not reject it.
- 76 focused Sensor/Fusion tests passed with seed 3145.
- Ruff lint/format on six changed Python files, mypy on 243 V3 sources and diff check passed.
- Full shared V3 suite: 4,493 passed with seed 3145.

No live HA test, planning edit, push or merge.
