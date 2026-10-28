# C1 solar-incidence Formula binding

Owning contracts: Layer 2 §3.6, §5.3 environmental formula configurations, §9; Layer 3 §4.8.2; Layer 1 §7 Topology. CA4-162 supplies the five-argument validator and frozen candidate opening view. The compiled configuration accepts exactly `opening_id`, `solar_binding_id`, and `mode`; the resolved plan freezes the selected opening, room, compass azimuth mapping version and opening fingerprint. The output contract is dimensionless (`1`) for geometry and W/m² for incident irradiance. Only the two ordered casa solar-angle claims and, in incident mode, two canonical W/m² inputs validate. The runtime has no topology or HA lookup. Direct geometry is zero at/below the horizon; incident mode adds diffuse to direct-normal irradiance times that geometry. Confidence inherits the lowest available required input, ties by input order.

## Five methods

- **Decision table:** geometry vs incident mode gives two or four ordered inputs and distinct claims/units; missing orientation, wrong room, wrong angle unit, and extra/unknown JSON fields reject; valid mode stages. Tests: `test_solar_modes_declare_distinct_units_and_freeze_one_opening`, `test_solar_configuration_rejects_nonclosed_shape`, `test_solar_binding_rejects_missing_orientation_wrong_room_and_wrong_unit`.
- **BVA:** elevation just below, at and just above zero; equality at horizon yields zero direct component. Missing one of four required inputs yields no result. Tests: `test_direct_component_horizon_boundary`, `test_each_required_irradiance_input_independently_controls_availability`.
- **MC/DC:** the runtime's four-member required-input conjunction has one all-available case and four independently absent members. The staging output check independently rejects wrong room with correct claim and unit with correct room. Tests above.
- **Property:** Hypothesis generates finite elevations from −π/2 to zero (seed 3145); direct proxy remains exactly zero. Test: `test_property_below_horizon_has_zero_geometric_direct_component`.
- **Mutation:** `python tests/v3/mutation_solar_incidence.py` copies the source and tests into an isolated temporary checkout, verifies the green baseline, and requires pytest assertion failures. Four selected mutants killed: horizon gate, frozen orientation, diffuse contribution, and required-input gate. No selected mutant survived.

An integrated `stage_fusion_candidates` test with the frozen core catalog additionally verifies that the resolved Opening plan changes the Fusion execution fingerprint when the selected orientation changes, while an unrelated Opening leaves it unchanged. The earlier `mutation_formula_staging_access.py` kills omission of the resolved-plan projection from that fingerprint.

## Verification

- Focused: 17 passed after the integrated test.
- Full V3 suite: 4,679 passed after the integrated test, seed 3145.
- Ruff lint and format: passed (694 files formatted).
- mypy: passed on 258 V3 source files.
- `git diff --check`: passed.
- Live HA: not run. Core `sun.sun` Sensor registration and composed bootstrap installation remain separate C1 dependencies.
