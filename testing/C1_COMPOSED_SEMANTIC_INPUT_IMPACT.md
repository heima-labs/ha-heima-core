# C1 composed Layer-2/4 semantic input impact — 2026-10-27

## Scope

Planning `c9a4dd8a`: Layer 0 §4.7 (`L0-COMPOSED-GENERATION`), Layer 2 §2.5 and Layer 4 §4.2/§8. `compare_semantic_input_impacts` now joins the exact Layer-2 input comparison with semantic upstream comparison. A Layer-2 source meaning change marks its direct Layer-4 resolver output as impacted; the staged semantic DAG carries that impact to downstream Layer-4 consumers without nesting upstream fingerprints. Removed lower and semantic producers classify their active consumers as `breaking`; directly edited resolver ids are omitted from entries while their output impact still propagates. The result is only the Layer-4 part of the composed impact inventory; it does not authorize a complete preview or commit.

The caller must supply each semantic candidate staged against its corresponding Layer-2 candidate. Current `StagedSemanticStaticCandidate` does not retain the Layer-2 generation id, so this function cannot independently prove that association. Full cross-layer validation and activation remain open.

## Five-method evidence

| Method | Cases |
|---|---|
| Decision table | Lower unchanged → empty; changed lower execution → direct + downstream `semantic_only`; removed lower/semantic producer → both `breaking`; direct edit of direct consumer → only downstream entry; independent removed heat source and changed physical occupancy → distinct classified consumers. |
| Boundary values | Empty candidate semantic graph, unchanged Layer-2 candidate, first meaning change, empty versus one directly edited id. |
| MC/DC | The `breaking if any(...) else semantic_only` decision is exercised by removed lower/semantic producer versus execution-only change. The direct-edit filter is exercised with the same lower change and edited id absent/present. Candidate type rejection is covered by the upstream comparison's existing tests; no other compound Boolean decision was added. |
| Property-based | Seed 3145; 24 examples vary lower execution change and direct-edit flag independently, checking exact resulting consumer-id set. |
| Mutation | `python tests/v3/mutation_semantic_input_composition.py`: green baseline, 3/3 selected mutants killed by actual test failures (drop lower propagation, drop lower entries, bypass direct-edit exclusion). |

## Verification

- Focused Layer-2/4 impact tests: 21 passed.
- Full V3 suite: 4,561 passed with Hypothesis seed 3145.
- Ruff lint and format passed; mypy passed on 250 V3 sources; `git diff --check` passed.
- No live HA test in this pure staging slice.
