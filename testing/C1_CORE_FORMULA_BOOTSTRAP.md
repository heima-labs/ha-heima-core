# C1 core Formula catalog bootstrap

Layer 2 §5.3 requires one bootstrap-frozen registry. `build_core_formula_registry` installs the two numeric entries, physical evidence, and solar incidence and freezes the catalog before returning it. It is a construction port for the future composed owner; no generation lifecycle yet calls it.

## Five methods

- **Decision table:** each of four exact core IDs resolves; an unknown ID rejects; registering after freeze rejects. `test_core_formula_bootstrap_installs_exact_current_entries_and_freezes`.
- **BVA:** the closed four-entry inventory is checked exactly, so omission of one entry and addition of an unregistered ID are distinguished. There is no numeric input boundary in this composition-only function.
- **MC/DC:** the factory has no compound Boolean decision; the registry's own guards are tested in `test_formula_registry.py`.
- **Property:** Hypothesis samples each core ID (seed 3145); repeated freeze returns the same immutable mapping and `resolve` returns its entry. `test_each_core_id_resolves_identically_after_repeated_freeze`.
- **Mutation:** `tests/v3/mutation_core_formula_bootstrap.py` verifies baseline then kills omission of solar, omission of physical, and skipped freeze in an isolated copy; no selected survivor.

## Verification

- Focused: 2 passed.
- Full V3 suite: 4,676 passed, seed 3145.
- Ruff lint/format: passed; mypy: passed on 259 V3 source files.
- `git diff --check`: passed.
- Live HA: not run. This factory remains to be called once by the composed lifecycle and does not supply the two core Sun Sensors.
