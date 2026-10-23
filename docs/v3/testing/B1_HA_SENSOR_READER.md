# B1 HA Sensor in-memory extraction — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §§3.1–3.3 and Layer 0's pre-DAG calendar view. `HASensorReader` reads each staged State or attribute path with one current `states.get` call, or consumes the ready `active_now` calendar view without querying HA state. It passes raw presence, `last_reported` and applicable metadata to the pure assessment in `B1_SENSOR_ASSESSMENT.md`. A present null attribute reaches interpretation and receives its type diagnostic; a missing attribute is a binding failure. The adapter keeps no cached value, performs no external fetch and grants no active-generation or fact-admission authority.

Five-method evidence:

- **Decision table:** missing/unknown/unavailable state and missing attribute → no raw input; present attribute including null → interpretation; valid state → report/unit assessment; calendar with unavailable extraction → fail closed; ready empty windows → no category; ready matching window → category.
- **Boundaries:** one State, one attribute with present null versus missing, an empty calendar tuple versus one active event, and a second HA lookup after the state changes.
- **MC/DC:** entity presence, HA state usability and attribute membership independently change raw availability; report timestamp and live unit independently change the downstream assessment. Calendar availability changes whether the reader can assess a calendar Sensor.
- **Property based:** seeded generated numeric HA state strings are read, then the registry value is changed to `20`; the next read always returns the current value and makes a second `states.get` call.
- **Mutation:** five selected mutants are killed: accepting an unavailable HA state, forgetting attribute presence, losing `last_reported`, losing the live unit and replacing the active calendar tuple.

The local tests use protocol-compatible State doubles. The isolated V3 HA lab running Home Assistant 2026.6.3 was restarted on 2026-10-23 and logged `HEIMA_V3_LAB_SENSOR_ASSESSMENT_PASS` after assessing an actual State's `last_reported`, numeric value and unit drift. The lab also logged `HEIMA_V3_LAB_SENSOR_FACT_PASS` for the separate fact-admission bridge. Its manifest is ephemeral probe data; no active-generation or complete-intake claim follows.
