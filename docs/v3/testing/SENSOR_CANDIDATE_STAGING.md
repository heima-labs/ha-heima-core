# Layer-2 Sensor definition candidates

Owner: current planning Layer 2 §§2.3–2.5 and §3. `SensorDefinition` combines a staged input with Location, fact type, reliability, optional source-age/numeric-bound gates, opening reference and presentation/evidence metadata. `stage_sensor_candidates` checks unique Sensor ids and `(fact_type, Location)` state claims through Layer 0's composed producer pass, including reserved fact-type ownership. It resolves room ids from `StagedRoomInventory` and optional openings from candidate declarations.

This is not a complete `RegistryGeneration`: Zone and Topology declarations are not yet authenticated by their own registries, FusionRules/Actuators/formulas and all downstream consumers are absent, and source-age scheduling, numeric-bound evaluation and source-shape diagnostic delivery are not wired. Person-classification evidence is rejected until a reviewed normalizer can prove explicit classification. No candidate is activated or persisted as a manifest.

## Decision table

| Sensor candidate | Spatial/claim state | Outcome |
|---|---|---|
| Unique id, valid fact type, registered room or casa, unclaimed state identity | References valid | Accept candidate claim |
| Same HA entity with distinct Sensor ids and fact identities | References valid | Accept both |
| Duplicate Sensor id or `(fact_type, Location)` | Any | Reject |
| Unknown room, opening, wrong owner room or passage | Any | Reject |
| Core-owned fact type such as `manual_hold.lifecycle` | Any | Reject |
| Physical evidence path | Exact id/scope and explicit admission/correlation | Accept candidate, except person classification pending normalizer |
| Numeric bounds or source-age field | Applicable interpretation/binding and valid shape | Accept candidate shape; runtime gate remains pending |

## Five-method evidence

- **Decision tables:** tests for two Sensors on one entity, same fact type at separate rooms, duplicate identities, reserved claims, spatial references and evidence policies exercise the rows above.
- **Boundary values:** reliability just below/at/inside/at/above `[0,1]`, bool, NaN, infinity and huge integer; numeric bounds ordered/equal/reversed, boolean and huge integer; absent/present/opening of type `passage`; empty through eight generated Sensors.
- **MC/DC:** opening absence/existence, kind and owner-room conditions are varied independently; numeric bounds require both a numeric interpretation and a valid ordered finite pair; physical evidence admission is tested independently of location and suffix.
- **Property:** Hypothesis generates zero through eight distinct Sensor ids and fact types; accepted claims remain exactly resolvable and count preserving. Seed `3145`.
- **Mutation:** `tests/v3/mutation_sensor_staging.py` killed four targeted mutants: accepting an unknown room, duplicate Sensor id, passage observation and out-of-range reliability.

The Room presentation-name helper is reused for explicit Sensor names; effective live HA entity names remain outside the staging comparison, per Layer 2 §2.7.

## Follow-up: authentic spatial candidates (2026-10-19)

The later candidate now requires `StagedZoneInventory` and `StagedTopology`
built from the identical `StagedRoomInventory` object. The old free-form zone-id
set and `CandidateOpeningReference` were removed. Tests vary the Zone and
Topology snapshot independently while holding the Sensor constant, reject an
unregistered Zone, and accept a registered Zone and owner-room window. The
missing/registered and same/different snapshot pairs supply decision and MC/DC
evidence; empty inventory, absent Opening, passage and owner-room boundaries
remain covered. The generated Sensor-claim property still runs with seed 3145.
`mutation_sensor_staging.py` now has a fifth targeted mutant for a mismatched
spatial snapshot; all five cause pytest test failures under the corrected
mutation-result gate. This remains candidate staging, with no active manifest.
