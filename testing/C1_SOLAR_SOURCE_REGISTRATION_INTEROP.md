# C1 solar source registration interoperability

The solar candidate-to-cycle test now prepares its generation with the real Layer-2 Sensor and Fusion registration builders. The Sun pair binds through the candidate fingerprint checks and produces two available facts; the solar Formula output has a bound variable-route analyzer port in the same generation. This replaces hand-built test source records, so the existing seven selected admission/binding mutants exercise the actual staged registration path.

## Five methods

- **Decision table:** valid candidate/manifest/source set binds; the existing tests independently reject observer, manifest and Sensor execution drift.
- **BVA:** the registration tests cover zero, one and two Sensors and zero/one Fusion rules; the solar interop case includes exactly two Sensor ports and one Fusion port.
- **MC/DC:** active generation, observer match and each Sensor fingerprint independently gate admission/binding; variable Fusion source identity is checked separately.
- **Property:** Hypothesis generates valid observer latitudes and verifies the real registration path admits two available facts under matching candidate identity, seed 3145.
- **Mutation:** `tests/v3/mutation_solar_pair_admission.py` isolated baseline and killed all seven selected cycle/binding mutants with the real registration builders.

## Verification

- Focused: 12 passed in `test_solar_pair_admission.py`.
- Full V3 suite: 4,757 passed, seed 3145.
- Ruff lint/format: passed (719 files); mypy: passed on 265 V3 sources; `git diff --check`: passed.
- Composed activation and live HA: not run.
