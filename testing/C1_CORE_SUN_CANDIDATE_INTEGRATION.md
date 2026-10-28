# C1 core Sun candidate integration

Layer-2 candidate staging adds the reserved `solar_elevation` and `solar_azimuth` Sensors when a Fusion uses `environment.solar_incidence.v1`. Both use the current core degree-to-radian conversion inventory. Their Sensor execution fingerprints include the frozen HA observer-location SHA-256 identity; other Sensor and Fusion fingerprints retain their own semantics. Archive restaging reconstructs the pair and rejects an observer-location change against the stored execution bytes. This slice does not activate a cycle or compute the trusted HA location fingerprint.

## Five methods

- **Decision table:** solar Formula present/absent, core conversion present/absent, valid/invalid observer identity and reserved Sensor ID collision are covered in `test_registry_solar_candidate.py`.
- **BVA:** observer fingerprint lengths 0, 63 and 64, plus non-hex 64-character input; valid exact 64-character identity stages.
- **MC/DC:** the solar Formula condition alone controls pair installation; the observer identity changes only the two generated Sensor fingerprints and the candidate definition fingerprint. A non-solar candidate ignores the observer identity.
- **Property:** Hypothesis generates 64-character hex observer identities and checks deterministic candidate bytes and Sensor fingerprints, seed 3145.
- **Mutation:** `tests/v3/mutation_registry_solar_candidate.py` isolated baseline and three selected mutants: omitted solar activation, discarded observer identity and unconditional activation. All killed.

## Verification

- Focused: 11 passed, including exact archive restage and changed-observer rejection.
- Full V3 suite: 4,723 passed, seed 3145.
- Ruff lint/format: passed (707 files); mypy: passed on 261 V3 sources; `git diff --check`: passed.
- Live HA and composed cycle activation: not run. The snapshot owner still must compute the observer-location identity and admit the Sun pair from one captured HA state.
