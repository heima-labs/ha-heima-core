# C1 semantic upstream consumer impact — 2026-10-27

## Contract and scope

Planning `c9a4dd8a`, Layer 0 §4.7 (`L0-COMPOSED-GENERATION`) and Layer 4 §4.2 (`L4-RESOLVER-SCOPE`), §8 (`L4-RELOAD`). The implementation adds `compare_semantic_upstream_input_impacts` over two already validated Layer-4 static candidates. It enumerates exact semantic source claims from enabled definitions, compares staged value contracts and execution fingerprints, propagates changed meaning through the DAG, and omits directly edited consumers from the impact record. It accepts candidate producer removal and preserves the cause as `breaking` for an active bound consumer. No manifest write, activation, or bootstrap behavior is added.

The current static stagers reject all `previous_cycle` bindings and support only the initial casa/room resolver shapes. The comparator reads every validated semantic binding and thus needs no separate exclusion when a future stager admits such a slot; that future behavior still needs dedicated tests. The presently supported graph has only one semantic dependency hop, so multi-hop propagation is present but not yet exercised by a genuinely staged candidate. The complete Layer-3–7 binding inventory and direct-edit set must come from their owning stagers before this result can be treated as a complete composed preview.

## Five-method design

| Method | Evidence |
|---|---|
| Decision table | Same active/candidate source → no entry; changed source execution version → `semantic_only`; removed source → `breaking`; direct consumer edit → omitted; unrelated signal-only edit → no upstream entry. Tests name these rows. |
| Boundary values | Empty candidate graph, identical candidate, first registered kind version `1`, next version `2`, and generated versions `1..8`. Empty `directly_edited_ids` versus one edited consumer. |
| MC/DC | The input gate's active/candidate type disjunction is independently exercised by the two invalid-input rows. The direct-edit type/element gate is independently exercised by the mutable-set and non-string-element rows. `source in changed_sources` affects propagation only beyond one hop, unavailable in currently supported staged shapes; this remains a stated test gap. |
| Property-based | Seed 3145, 24 generated examples across registered versions and direct-edit status. An entry exists exactly when upstream execution version differs and the consumer is not directly edited. |
| Mutation | `python tests/v3/mutation_semantic_upstream_consumer_impact.py`: green baseline, 2/2 selected mutants killed by actual pytest assertions (false changed-source seed, bypassed direct-edit exclusion). The multi-hop propagation branch has no non-fabricated staged fixture yet. |

## Verification

- Focused: 9 passed with `--hypothesis-seed=3145`.
- Full `tests/v3`: 4,556 passed with `--hypothesis-seed=3145`.
- Ruff lint passed; Ruff format passed after formatting the new files.
- Mypy passed on 250 V3 source files.
- No live Home Assistant test; this is a pure staging/impact slice.
