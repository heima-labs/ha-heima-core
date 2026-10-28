# C1 HA solar pair cycle admission

`HASolarPairAdmission` fences both bound Sun producers against one active generation, compares the current HA observer-location identity with the staged identity, then assesses both attributes from one `sun.sun` read. It forwards each changed state transition inline. Location drift emits two unavailable facts without reading Sun, so unrelated owners can continue; a failed producer, assessment, diagnostic or forwarding path blocks this admission owner. The enclosing cycle still owns abort and complete-intake proof.

## Five methods

- **Decision table:** matching/drifted observer, available/missing attribute, active/swapped generation and successful/failed forwarding are exercised in `test_solar_pair_admission.py`.
- **BVA:** source age at 1800 seconds is available; at 1801 seconds both facts are unavailable. The location capture boundary tests are in `test_solar_observer_location.py`.
- **MC/DC:** location match alone changes HA read versus unavailable output; one missing attribute changes only its own fact; generation swap blocks before HA; forwarding failure blocks reentry.
- **Property:** Hypothesis varies finite latitude with the other location fields fixed and verifies that only exact staged identity permits available geometry, seed 3145.
- **Mutation:** `tests/v3/mutation_solar_pair_admission.py` isolated baseline and four selected mutants: ignored location drift, double read, missing generation preflight and dropped forwarding. All killed.

## Verification

- Focused: 9 passed.
- Full V3 suite: 4,746 passed, seed 3145.
- Ruff lint/format: passed (713 files); mypy: passed on 263 V3 sources; `git diff --check`: passed.
- Live HA: not run. Binding this admission owner to the composed cycle and fresh-intake provenance remains open.
