# CA4-159: Layer-4 casa transition event declarations

Planning source: clean/read-only `b74eb49b`, Layer 4 §§4.1, 9.3 and §11; Layer 0 §4/§4.7. This is a focused prerequisite for Layer-4 semantic generation staging. It does not install an adapter or a producer in the current composed candidate. The future Layer-4 staging owner must attach `StagedCasaTransitionAdapter` only after validating the corresponding semantic resolver output. The event owner is copied from that staged state output; this block chooses no owner literal.

## Behavior and test design

Decision table (`tests/v3/runtime/test_semantic_transition_event_declarations.py`):

| Staged adapters | Accepted declarations |
|---|---|
| none | none |
| casa occupancy | occupancy.departure, occupancy.return |
| casa presence | presence.departure, presence.return |
| both, any order | exactly those four in canonical order |
| non-casa, unreviewed state output or wrong resolver kind | reject at adapter construction |
| duplicate adapter or non-typed snapshot | reject before composition |

Boundary values: empty versus one versus both reviewed adapters; room versus casa; one versus duplicate adapter; exact casa key versus an otherwise registered room key in the composed index. The typed tuple boundary prevents a mutable staged inventory.

MC/DC: the changed production code has no compound Boolean decision. Each independent validation guard (typed output, casa scope, reviewed type, matching resolver kind, typed snapshot, typed member, duplicate kind) is exercised by a case that changes its outcome while leaving the earlier guards satisfied.

Property test: generated unique subsets of the two reviewed adapter kinds preserve exact count (`2 × adapters`) and declaration order under input reversal. Hypothesis seed 3145; shrinking enabled.

Mutation test: `tests/v3/mutation_semantic_transition_event_declarations.py` copies the code/tests to a temporary directory and kills five selected mutants: permitting a room adapter, permitting an unreviewed output, permitting a wrong resolver kind, ignoring duplicate adapters and replacing the staged owner. All five were behaviorally killed.

Regression first: before implementation, the focused pytest target failed at collection with `ModuleNotFoundError` for the required declaration module. After implementation, 12 focused tests passed at seed 3145.

## Scope and remaining work

No active Layer-4 semantic generation exists yet in this worktree. The declaration helper must be called by its eventual staged resolver owner and its returned event claims composed with the same generation. State and episode FactTypeClaims, runtime adapter emission, source authorization, deduplication, archive restage and cross-layer activation remain pending. No HA live test, planning edit, push or merge.
