# C1 solar candidate to cycle binding

The Layer-2 candidate retains its staged HA observer-location identity. `bind_ha_solar_pair_admission` now binds the exact generated Sun pair to a prepared composed generation only when the Layer-2 manifest reference, snapshot location and both Sensor source execution fingerprints match the candidate. The resulting owner performs the one-read cycle admission verified in `testing/C1_HA_SOLAR_PAIR_ADMISSION.md`. The composed lifecycle must still construct this binding at activation.

## Five methods

- **Decision table:** matching candidate/snapshot/manifest/source binds; location mismatch, Layer-2 manifest mismatch and source fingerprint drift reject before HA access.
- **BVA:** candidate staging allows no pair without a solar rule and exactly two reserved Sensors with one; the binder requires both. Observer SHA-256 shape is checked at candidate and admission boundaries.
- **MC/DC:** each of the three independent identity comparisons rejects when altered alone, with the other two unchanged.
- **Property:** Hypothesis generates valid observer latitudes and verifies successful candidate-to-cycle binding and two available facts, seed 3145.
- **Mutation:** `tests/v3/mutation_solar_pair_admission.py` isolated baseline and killed omitted observer comparison, omitted Layer-2 fingerprint comparison and omitted Sensor execution check. Its four cycle-admission mutants remain killed.

## Verification

- Focused: 12 passed in `test_solar_pair_admission.py`.
- Full V3 suite: 4,749 passed, seed 3145.
- Ruff lint/format: passed (713 files); mypy: passed on 263 V3 sources; `git diff --check`: passed.
- Live HA and composed activation: not run.
