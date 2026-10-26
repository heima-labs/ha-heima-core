# C1 Layer-4 fixed casa definition staging, 2026-10-26

Planning source: read-only clean `b74eb49b`, Layer 4 §§4.1–4.2, 5.2, 9.2,
9.3 and 10. This block stages the three fixed, signal-free casa state kinds:
`casa_occupancy`, `presence` and `occupied_without_residents`. Their output
types, exact input slots and `FactValueContract`s come from the core table.
The caller supplies registered implementation versions and the candidate
Layer-2 value-contract inventory. Only enabled definitions enter the DAG.
No signal route, generic activity profile, fingerprint or active generation
is created. A trusted caller must supply a truthful Layer-2 candidate
inventory; this helper does not authenticate its origin.

Decision table:

| Conditions | Result | Test |
|---|---|---|
| Registered kind/version, casa, exact ordered inputs and value contracts, all upstream outputs enabled | Stage output and stable DAG; attach only the two reviewed transition adapters | `test_three_casa_definitions_bind_exact_types_and_stage_dag` |
| Definition disabled | No output, adapter or DAG node | `test_duplicate_definition_or_output_rejects_and_disabled_is_excluded` |
| Unknown/mismatched kind/version/scope, unknown parameters or bindings | Reject candidate | `test_invalid_version_scope_binding_or_type_rejects`, parameter and unknown-kind tests |
| Missing/mis-typed Layer-2 input or missing semantic predecessor | Reject candidate | `test_invalid_version_scope_binding_or_type_rejects` |
| Duplicate resolver ID or exact output claim | Reject candidate | `test_duplicate_definition_or_output_rejects_and_disabled_is_excluded` |

Boundary values: zero enabled definitions (disabled only), one fixed input,
two semantic predecessors, absent input, wrong Location, version 0 and a
noninteger version, empty/nontext versus nonempty IDs. These are the finite
claim and identity boundaries; no time or numeric threshold is added.

MC/DC: `(ID is not str) OR empty` is exercised by a nonempty valid ID, `None`
and `""`. `(version is not int) OR version < 1` is exercised by valid positive
integer, string and zero. The exact binding tuple is compared as one closed
schema value; tests independently perturb count, Location and origin.

Property: Hypothesis permutes the three enabled definitions (20 examples,
seed 3145). The exact output inventory and DAG order stay constant, with the
derived claim after both prerequisites.

Mutation: `tests/v3/mutation_semantic_casa_definition_staging.py` runs four
selected isolated mutants. Version check, exact scope, typed input and
upstream DAG edge mutants were all killed (4/4).

Focused: 16 passed with seed 3145. Ruff lint/format passed for changed Python
files; mypy passed on 232 V3 source files. The shared V3 suite
`.venv-v3/bin/python -m pytest -q -c pytest-v3.ini tests/v3 --hypothesis-seed=3145`
passed 4,374 tests in 37.19 seconds, including concurrent continuity and
event delivery edits. `git diff --check` passed. No live Home Assistant test,
planning edit, push or merge.
