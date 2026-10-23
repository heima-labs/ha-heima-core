# B1 Sensor availability assessment — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §§3.1–3.3 and Layer 1 §§3–4. `assess_sensor_reading` takes one transient binding result and explicit HA metadata. It runs the staged interpretation only after binding, report-age and source-unit gates. An unavailable result has no confidence; a valid result uses the Sensor's declared reliability. Device and state class drift are diagnostic-only. Numeric bounds apply to the canonical converted value. This is a pure pre-activation mechanism, not an authenticated HA intake or `HouseFact` admission.

Five-method evidence:

- **Decision table:** absent raw binding → unavailable without interpretation; invalid/future/stale report or wrong quantitative unit → unavailable; invalid interpretation or out-of-range converted number → unavailable; usable value → available at declared reliability; class metadata drift only adds diagnostics.
- **Boundaries:** report at 10 s plus 1 µs, exactly 10 s, current instant, 1 µs in the future, missing/naive timestamp and a very large valid age window; numeric values just below, at and above both inclusive bounds; a Fahrenheit source converted to Celsius before the bound check.
- **MC/DC:** the report-age compound gate varies missing/naive, future and stale independently with all other gates valid. Raw presence, unit match and numeric range each independently change availability. Class drift independently changes diagnostics without changing availability.
- **Property based:** seeded finite numbers check that every available bounded numeric result is within the declared interval and has confidence, while every unavailable result has none.
- **Mutation:** five selected source mutants are killed by the focused tests: skipped missing binding, accepted stale report, accepted unit drift, skipped bounds and class drift incorrectly blocking a usable value. The large-window regression first failed on a `timedelta` overflow.

The HA adapter still needs to supply one actual in-memory State/calendar extraction, `last_reported`, applicable metadata and the bound Sensor generation, then build and admit the `HouseFact`. No live HA test or complete-intake claim is made by this block.
