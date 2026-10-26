# C1 Layer-4 exact indirect-signal route staging, 2026-10-26

Planning source: read-only `b74eb49b`, Layer 3 §6.3 and Layer 4 §§4.1, 4.2,
6 and 10. This staging prerequisite accepts projections of trusted frozen
Layer-3 `IndirectAssistanceContract`s and already staged semantic consumers.
It admits only the four approved initial `(contract_id, signal_type,
resolver_kind_id, claim_parameters, positive_assertion, confidence_kind,
legal_scopes)` combinations. It freezes an O(1) index by exact
`(resolver_kind_id, canonical claim parameters, Location)` and rejects
duplicate contracts or exact targets. This does not validate emitted signal
payloads, TTL, artifact/freshness gates, live eligibility, expiry jobs,
semantic priorities, or a complete Layer-4 generation. The caller must
provide truthful frozen contract and consumer inventories.

Decision table:

| Input case | Result | Tests |
|---|---|---|
| Approved contract and matching exact room consumer | One exact immutable route | first test, activity-profile cases |
| No contracts and no declared signal consumers | Empty route index | empty case |
| A declared signal consumer has no matching approved registered contract/parameter set | Reject candidate | empty and activity-profile cases |
| Unknown/mismatched contract field, including wrong signal type, assertion, confidence or legal scope | Reject candidate | contract parameter table |
| Matching consumer with unauthorized scope | Reject candidate | scope case |
| Duplicate contract id or exact consumer target | Reject candidate | duplicate cases |

Boundary value analysis: empty contract index, one room, three distinct room
targets, same kind at different room, casa versus room scope, and one versus
two consumers at the same exact target. This block adds no time or numeric
threshold; TTL belongs to the later Layer-3 emission gate.

MC/DC: the contract admission decision is a disjunction of wrong signal type,
unknown contract id, unequal approved `(kind, parameters, assertion,
confidence)` tuple, and wrong legal scopes. Each has a passing baseline and
a separate perturbation that rejects while the other fields remain valid;
tuple elements have separate kind, parameter, assertion and confidence cases.
The exact-target and legal-scope guards are single conditions.

Property: Hypothesis permutes three room consumers (20 examples, seed 3145)
and asserts the exact route-key set is invariant to declaration order.

Mutation: `tests/v3/mutation_semantic_signal_route_staging.py` runs four
selected isolated mutants. Signal-type admission, approved tuple comparison,
scope rejection and exact-target rejection all were killed (4/4).

Focused: 14 passed with seed 3145. Ruff lint/format passed on the changed
Python files, and mypy passed on 234 V3 source files. The shared full V3
suite `.venv-v3/bin/python -m pytest -q -c pytest-v3.ini tests/v3
--hypothesis-seed=3145` passed 4,397 tests in 39.92 seconds. One earlier
shared run caught a test/source edit overlap (four old fixture expectations);
the focused tests and final full suite passed after the fixtures were updated.
`git diff --check` passed. No live Home Assistant test, planning edit, push
or merge.
