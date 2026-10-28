# C1 Layer-3 SampleBinding source uses — 2026-10-28

## Contract and scope

Planning `c9a4dd8a`, Layer 3 §4.2 and Layer 0 §4.7. `sample_source_uses` projects every exact `ResolvedFactSlot` from an assembled `StagedSampleBindingShape`, preserving separate anchor, named-feature and outcome uses even when they name the same fact claim. Interval anchors and `NoOutcome` contribute no source. This is a staging prerequisite only: the shape has not passed the learning-family validator, historical coverage or learner-instance admission, so these uses are not yet authoritative composed consumer bindings.

## Five-method evidence

| Method | Cases |
|---|---|
| Decision table | Interval/NoOutcome → empty; interval/feature/point → feature and outcome; transition or event anchor → anchor plus applicable features/outcome. |
| Boundary values | Zero, one, two and three source uses; same source used by two roles remains two uses. |
| MC/DC | Anchor source presence, each feature, and outcome source presence independently change the output. |
| Property-based | Eight generated interval/event-anchor choices verify exactly one anchor use when the anchor has a source (seed 3145). |
| Mutation | Green baseline and 3/3 selected mutants killed by pytest failures: lose anchor, features or outcome. |

## Verification

- Focused source-use tests: 7 passed (seed 3145).
- Full V3 suite: 4,597 passed (seed 3145).
- Ruff lint/format, mypy on 252 sources and `git diff --check` passed.
- No live HA test; no learner generation was activated.
