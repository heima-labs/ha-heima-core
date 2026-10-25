# C1 CA4-158 core household producer signatures

Date: 2026-10-25. Planning `ed46e7a8`, clean/read only. Owning contracts:
Layer 2 §§2.5, 2.8.1, 2.9 and §9; Layer 0 §4.7. This is the pure staging
extractor only. The composed registry/archive and impact-index integration is
owned by the main C1 task.

The new extractor returns immutable records containing the stable
`core_producer_id`, exact fact claim, value contract and SHA-256 execution
fingerprint. The hash input is the contract's RFC-8785 canonical JSON array
`[core_producer_id, implementation_version, schema_id, inputs]`. Each producer
currently uses core version `1`. Calendar keywords use the already staged
classifier's NFKC/casefold/whitespace normalization, then unique canonical
order. The fixed unavailable presence record appears only when no tracked
resident generated a FusionRule. An exact claim-to-signature view is provided
for the consumer impact index.

## Five test-design techniques

| Technique | Evidence |
|---|---|
| Decision table | No calendar sources yields empty source lists; guest keywords affect only guest stay; absence keywords affect only planned absence; guest defaults affect only guest stay; zero tracked residents includes static presence; one tracked resident excludes it. Tests `test_exact_contract_projection_for_no_sources_and_untracked_presence`, `test_declared_projections_include_only_own_normalized_configuration`, `test_untracked_resident_list_is_diagnostic_only_but_tracked_uses_fusion`. |
| Boundary values | Zero/one source, zero/one tracked resident, zero/one guest room, one/two keywords, and duplicate normalized keywords are covered. Invalid empty keyword lists are rejected by upstream declared-context staging and are outside this extractor. |
| MC/DC | The input guard is `not staged_type OR not person_plan_type`: each invalid operand independently raises while the other is valid (`test_requires_staged_inputs`). The zero-tracked condition independently selects the third record (`test_untracked_resident_list_is_diagnostic_only_but_tracked_uses_fusion`). The absent-source branch is covered with both absent and present cases. |
| Property based | Thirty reproducible generated keyword strings and their case-swapped forms produce the same guest signature. Hypothesis shrinks failures. |
| Mutation | Isolated copy runner `tests/v3/mutation_core_household_producer_signatures.py` killed three selected mutations: guest version bump, dropped guest defaults, and static presence incorrectly retained with a tracked resident. No survivors in this selected scope. |

Regression-first: the focused suite failed at collection before implementation
because the module did not exist. After implementation, eight focused tests
passed with Hypothesis seed 3145; all three selected mutations were killed.
Ruff format and lint passed for the three new files; mypy passed for the new
source. No live HA test or full V3 suite was run in this independent slice.

During integration the record constructor was sealed against direct construction;
the added regression failed before that hardening. The combined V3 suite then
passed 3,944 tests with Hypothesis seed 3145.
