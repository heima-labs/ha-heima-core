# C1 Layer-4 exact semantic DAG staging, 2026-10-26

Planning source: clean read-only `b74eb49b`, Layer 4 §§4.1–4.2, 5.2 and 10.
This block receives only already validated, enabled **state** output claims and
their already resolved same-cycle semantic input keys. It neither validates
core kind/schema/value contracts nor activates a generation. Lower Layer-2,
signal and previous-cycle inputs are excluded from this edge set. Its output
is an immutable ordered plan and exact `(fact_type, Location)` producer map.

Decision table:

| Candidate condition | Result | Tests |
|---|---|---|
| Empty candidate | Empty immutable DAG | `test_empty_and_single_node_boundaries` |
| Unique IDs/outputs, all exact dependencies present, acyclic | Stable topological order; independent ready nodes by `resolver_id` | `test_exact_dependency_order_uses_claim_key_and_stable_resolver_id`, property |
| Duplicate resolver ID or exact output claim | Reject candidate | `test_invalid_candidate_rejects_atomically` |
| Missing exact upstream claim, including same fact type at a different Location | Reject candidate | `test_invalid_candidate_rejects_atomically` |
| Duplicate upstream binding | Reject candidate | `test_mcdc_missing_claim_and_duplicate_binding_are_independent` |
| Self-edge or multi-node cycle | Reject candidate | `test_invalid_candidate_rejects_atomically` |

Boundary value analysis: zero and one node; self-edge; two-node cycle; exact
`casa` versus registered `room` keys; primitive empty/non-text versus nonempty
resolver ID. These are the meaningful graph and identity transitions. No
numeric or temporal bound is introduced by this block.

MC/DC: the resolver-ID decision rejects `(type is not str) OR (empty)`. With
nonempty text both conditions are false and construction succeeds; `None`
changes the first condition alone, `""` changes the second alone. Other
decisions are single-condition guards. Missing input and duplicate binding
are separate rejection decisions, checked separately.

Property test: Hypothesis permutes four definitions (25 examples, seed 3145)
and asserts identical DAG order with both independent nodes and transitive
dependencies. This checks order independence without copying the topological
algorithm into the oracle.

Mutation testing: `tests/v3/mutation_semantic_dag_staging.py` runs four
selected isolated source mutations. Duplicate-output rejection, exact input
lookup, stable ready-node tie break and cycle rejection were all killed by
the focused tests (4/4); no survivor.

Regression: the focused test first failed at collection because the module
did not exist. After implementation, 13 focused tests passed with
`--hypothesis-seed=3145`. Ruff lint and format passed for the three changed
Python files; mypy passed on 231 V3 source files; `git diff --check` passed.
Full V3 suite: shared concurrent-worktree run
`.venv-v3/bin/python -m pytest -q -c pytest-v3.ini tests/v3 --hypothesis-seed=3145`
passed, 4,350 tests in 39.51 seconds. It included the semantic DAG, manual
bridge and continuity changes present at that point.
No live Home Assistant test, planning edit, push or merge.
