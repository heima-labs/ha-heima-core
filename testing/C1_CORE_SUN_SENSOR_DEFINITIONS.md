# C1 core Sun Sensor definitions

Layer 2 §3.6 and §9: the core factory supplies exactly `solar_elevation` and `solar_azimuth` as casa Sensors reading `sun.sun` attributes `elevation` and `azimuth`. Both use the same staged declared-attribute `deg→rad` conversion (`angle.degrees_to_radians.v1`, version `1`), `NumericInterpretation`, reliability 1.0 and 1800-second source age. Canonical bounds are elevation `[−π/2, π/2]` and azimuth `[0, 2π]`. These definitions stage through the ordinary Sensor candidate path. The pair is a construction port; the composed generation still has to decide when to add it, reserve paths and claims, and fingerprint the current HA observer location.

## Five methods

- **Decision table:** both exact IDs, claims and attribute paths stage; a missing source, invalid numeric input, or out-of-range angle is unavailable in the existing Sensor assessment. Tests `test_core_sun_pair_has_exact_reserved_paths_claims_and_shared_conversion` and `test_either_missing_or_nonnumeric_angle_stays_unavailable`.
- **BVA:** elevation just below/at −90° and at/just above 90°; azimuth just below/at 0° and at/just above 360°; source report age just below/at/just above 1800 seconds. Tests `test_solar_angle_bounds_apply_after_degree_conversion` and `test_solar_source_age_has_inclusive_thirty_minute_boundary`.
- **MC/DC:** the existing Sensor availability path has independent source-present, numeric-valid, within-bounds and fresh-report conditions; tests vary each with the others valid. The core factory itself has no compound Boolean decision.
- **Property:** Hypothesis finite generated elevations within [−90°, 90°] remain available and equal the canonical conversion, seed 3145. `test_property_finite_elevation_in_declared_range_is_available`.
- **Mutation:** isolated `tests/v3/mutation_core_solar_sensors.py` verifies a green baseline and kills wrong conversion divisor, 1801-second age, widened elevation upper bound and wrong azimuth attribute. No selected survivor.

## Verification

- Focused: 14 passed.
- Full V3 suite: 4,693 passed, seed 3145.
- Ruff lint/format: passed (701 files); mypy: passed on 260 V3 sources; `git diff --check`: passed.
- Live HA: not run. The HA home-location fingerprint, frozen `sun.sun` snapshot sharing, core registration at composed staging and cycle activation are not verified in this slice.
