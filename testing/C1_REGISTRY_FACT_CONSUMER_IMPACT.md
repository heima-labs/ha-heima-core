# C1 composed Layer-2 fact-consumer impact

Planning source: read-only `e1fc0acc`, Layer 0 §4.7 and Layer 2 §§2.3/9,
including CA4-160. The existing pieces extracted exact producer signatures,
computed transitive Fusion changes, and classified consumer bindings, but
the caller had to join them manually. Omitting `impacted_source_keys` lost a
Fusion consumer whose own execution fingerprint stayed unchanged while its
input changed. `compare_registry_fact_consumers` now takes the active and
candidate staged registries plus the finite consumer binding inventory and
composes these three mechanisms. Exact per-source cooking claims remain
independent in the same room. A missing producer or changed
`FactValueContract` is breaking; a transitive execution-only change is
semantic-only. Lower-level `test_fact_consumer_impact.py` covers structured
`schema_id` changes, numeric unit and categorical vocabulary changes; this
block verifies the composed real-candidate boolean-to-categorical case.
The wrapper returns entries for the canonical Layer-0 impact record; it
neither builds that record nor activates a candidate.

## Five-method test evidence

- **Decision table:** unchanged candidate → no entry; remove the oven source
  → only its exact consumer breaking; change cooktop reliability → direct
  consumer semantic-only and unchanged-own-signature Fusion consumer
  semantic-only; boolean-to-categorical mode contract → breaking; remove
  oven and change Fusion input for the same consumer → one breaking entry
  with both causes. Tests `test_per_source_cooking_*`,
  `test_changed_contract_*`, and `test_breaking_takes_priority_*`.
- **Boundary values:** empty binding inventory returns no entries, one removed
  per-source claim leaves its sibling unaffected, noncandidate inputs reject,
  and an active contract mismatch rejects before preview. Tests
  `test_empty_inventory_*` and `test_active_contract_mismatch_*`.
- **MC/DC:** the wrapper adds no compound Boolean decision. Its active,
  candidate and tuple guards are sequential and independently exercised;
  lower-level classification retains its own decision-table/MC/DC evidence.
- **Property testing:** Hypothesis generates all combinations of oven
  presence and cooktop reliability change. The oven consumer appears iff
  the oven is removed; the derived Fusion consumer appears iff the cooktop
  input changed. Seed 3145, 25 examples.
- **Mutation testing:** isolated
  `tests/v3/mutation_registry_fact_consumer_impact.py` killed three selected
  mutants: omitted transitive keys, reused old signatures for the candidate,
  and replaced the active contract inventory. No selected survivor.

Focused: `.venv-v3/bin/python -m pytest -q -c pytest-v3.ini
tests/v3/runtime/test_registry_fact_consumer_impact.py
tests/v3/runtime/test_fact_consumer_impact.py
tests/v3/runtime/test_fact_consumer_inventory.py
tests/v3/runtime/test_layer2_impacted_sources.py --hypothesis-seed=3145` → 39
passed. Ruff lint/format on the three new Python files and mypy on the new
source passed. The shared full V3 suite passed 4,513 tests with seed 3145; Ruff, mypy on 246 sources and diff check passed.
No live HA test, planning edit, push or merge.
