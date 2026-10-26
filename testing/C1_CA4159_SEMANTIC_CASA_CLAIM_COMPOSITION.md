# CA4-159: compose reviewed casa semantic outputs with exact event claims

Planning source: clean/read-only `b74eb49b`, Layer 4 §§4.1–4.2, 9.3 and §11; Layer 0 §4/§4.7. This is a claim-composition bridge from previously validated, typed casa transition adapters into one Layer-0 candidate inventory. It does not validate full semantic definitions, compile the DAG or activate a semantic generation.

## Decision table and tests

| Staged adapter input | Base inventory | Outcome |
|---|---|---|
| none | existing system.health | retain base, no semantic claims |
| casa occupancy only | empty | occupancy state at casa and its two events |
| both reviewed casa adapters | empty | two states and four exact casa events, in stable order |
| casa occupancy | occupancy room claim, same owner | retain room and add casa |
| casa occupancy | conflicting type owner or duplicate casa state key | reject whole candidate |
| presence | conflicting episode event owner | reject whole candidate |
| removed presence adapter | existing exact event consumer | breaking impact |
| duplicate adapters, wrong snapshot/base type | any | reject |

Boundary analysis: zero, one and two reviewed adapters; room and casa exact keys; one versus duplicate adapter; matching versus conflicting type owner; event same fact type at a different Location stays absent. Tests assert the prior immutable base inventory survives failed restage.

MC/DC: no compound Boolean decision was added. The single base-type guard is independently toggled by typed and untyped inputs; duplicate adapter, type-owner and exact-key guards belong to called staging owners and their outcomes are exercised here as integration cases.

Property test: Hypothesis generates unique subsets of the two reviewed resolver kinds. Reversing adapter order yields identical state and event inventories, with exactly two events per installed adapter. Seed 3145; shrinking enabled.

Mutation test: `tests/v3/mutation_semantic_casa_claim_composition.py` executes in an isolated temporary copy. Four selected mutants were behaviorally killed: bypass base validation, omit adapter event derivation, omit added state keys, and omit added event keys.

Regression first: before implementation, the focused test failed at collection with `ModuleNotFoundError` for the missing composition module. Ten focused tests passed after implementation at seed 3145.

The combined full V3 suite passed 4,323 tests with seed 3145; Ruff lint and
changed-file format, mypy 228 sources and diff check passed.

## Remaining integration

Layer-4 §4.2 semantic definition, input/signal binding, fingerprint, DAG and activation staging remain open. The future generation owner must call this bridge only after that validation and must atomically swap the resulting inventory with the semantic generation. No live HA test, planning edit, push or merge.
