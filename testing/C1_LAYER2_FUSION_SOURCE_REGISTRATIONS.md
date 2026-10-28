# C1 Layer-2 Fusion source registrations

`layer2_fusion_registrations` derives each variable-route analyzer registration from the staged Fusion rule's exact state claim and execution fingerprint. It preserves `fusion_id` as `source_id` and leaves `route_fingerprint` unset in the registration; evaluation computes the selected input route from current facts. Solar Formula Fusion rules follow the same path. These records join the Sensor records in later complete Layer-2/4 producer assembly.

## Five methods

- **Decision table:** no Fusion returns no registrations; one direct rule and one solar Formula rule each yield one analyzer record with the correct output claim.
- **BVA:** empty and singleton Fusion inventories are checked, including the solar rule's claim.
- **MC/DC:** source kind, stable rule ID, execution fingerprint and absent staged route are asserted separately. The output claim is independently checked against the composed candidate inventory.
- **Property:** Hypothesis varies the stable Fusion ID and verifies the source ID and configuration fingerprint follow the candidate, seed 3145.
- **Mutation:** `tests/v3/mutation_layer2_fusion_registrations.py` isolated baseline and killed wrong source kind, wrong source ID and missing execution identity.

## Verification

- Focused: 4 passed.
- Full V3 suite: 4,757 passed, seed 3145.
- Ruff lint/format: passed (719 files); mypy: passed on 265 V3 sources; `git diff --check`: passed.
- Composed activation and live HA: not run.
