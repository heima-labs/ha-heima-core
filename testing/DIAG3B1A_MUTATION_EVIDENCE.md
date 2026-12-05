# DIAG-3b1a mutation evidence

Selected `mutmut` run: `_divergence_holds` and `HAActiveCycle.recovery_key_counts`,
with refreshed changed tests. Initial result: 53 killed, 24 survived.

The survivor changing the `remaining_seconds` floor from `0.0` to `1.0` exposed
a missing boundary assertion. After adding a past-expiry live-hold case, that
specific mutant failed at `test_live_owner_sections_and_hold_durability` with
`assert 1.0 == 0`. The normal test passed. The other 23 survivors were 22
serialization field-name substitutions (outside C-08 for this slice) and one
runtime-neutral `cast` type-argument substitution. The test now compares the
complete hold record, but no second full mutation run was performed.

The full `v3_gates.sh --coverage-gate CA4-232 CA4-233` run after these changes
passed: 6,153 tests passed, one skipped; Ruff, mypy, economy, diff and spec
coverage passed.
