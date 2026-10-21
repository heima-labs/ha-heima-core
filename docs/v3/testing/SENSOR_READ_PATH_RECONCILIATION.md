# One Sensor per readable signal path — spec correction

Planning `23d3e9d`, Layer 2 §3, CA4-140. Prior candidate staging let two
Sensor definitions with distinct `sensor_id` and fact claims read the exact
same HA state path. A new regression failed before the fix because the
candidate accepted them. Staging now rejects a repeated immutable binding
(`StateReadBinding`, `AttributeReadBinding` or `CalendarWindowReadBinding`),
irrespective of Location or fact type. One HA entity may still offer multiple
different readable paths, such as state and attribute or two attributes.

| Technique | Evidence |
|---|---|
| Decision table | Same/different entity; same/different binding kind; same/different attribute; same path at same/different Location; duplicate Sensor id handled by its existing earlier gate. |
| Boundary values | Zero and one Sensor remain valid; the second matching binding is rejected. Exact attribute equality differs from the adjacent different-attribute case. |
| MC/DC | The new duplicate-path decision has one atomic membership condition. Tests hold fact identity and Location fixed while changing only binding; a separate case holds binding fixed while changing Location. No new compound decision. |
| Property | Hypothesis generates two state entity ids: staging succeeds exactly for distinct paths and rejects equal paths, regardless of distinct Sensor ids and fact claims. |
| Mutation | `mutation_sensor_staging.py`: two new mutants (skip membership check, forget prior paths) killed; full selected script killed 9/9. |

Focused suite: 30 passed. This is candidate validation only; core-generated
Person Sensors and `presence.household` FusionRule are future C1 work. Full
V3 gate: 2,901 passed (seed 3145); mypy 83 sources, Ruff lint/format and
diff check passed.
