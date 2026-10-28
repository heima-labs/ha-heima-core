# C1 Layer-3 resolved source persistence kind — 2026-10-28

## Contract and scope

Planning `c9a4dd8a`, Layer 3 §4.2, Layer 0 §4.7 and CA4-159. A `ResolvedFactSlot` now retains the exact `state` or `event` persistence kind established by its owner-side claim check. Layer-3 source-use extraction carries that resolved value with the source. This lets future validated consumer binding export distinguish event removal from state value-contract impact without reinterpreting the original declaration. It does not admit a learner generation.

## Five-method evidence

| Method | Cases |
|---|---|
| Decision table | Exact state claim → state; exact event declaration → event; wrong persistence kind or absent exact producer → reject. |
| Boundary values | Zero versus one exact claim; one state or event source; duplicate uses of a resolved source retain the same kind. |
| MC/DC | Independent state and event resolver paths assign the matching kind; their wrong-kind paths remain covered by existing tests. |
| Property-based | Existing generated unclaimed room ids never resolve a state source; generated anchor choice in source-use tests preserves the kind carried by each resolved source. |
| Mutation | Green baseline and 2/2 selected mutants killed by pytest failures: state mislabeled event and event mislabeled state. |

## Verification

- Focused source-resolution/source-use tests: 41 passed (seed 3145).
- Full V3 suite: 4,597 passed (seed 3145).
- Ruff lint/format, mypy on 252 sources and `git diff --check` passed.
- No live HA test; learner admission and composed impact remain open.
