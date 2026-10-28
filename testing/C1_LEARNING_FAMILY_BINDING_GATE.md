# C1 learning-family SampleBinding gate — 2026-10-28

## Contract and scope

Planning `c9a4dd8a`, Layer 3 §§4.1.1–4.2. A trusted core `RegisteredBindingValidator` supplies kind/version, `NoOutcome` permission, live-publication intent and a pure family validator. `check_sample_binding_family` rejects `NoOutcome` when the family does not permit it, requires `runtime_resolvable` for a live-publishing type, runs the registered validator and returns a sealed family-checked binding. This is a component for the future frozen learning-type registry, not that registry or full learner admission. Retention, history requirements, scope and instance fingerprints remain separate gates.

## Five-method evidence

| Method | Cases |
|---|---|
| Decision table | Ordinary outcome/analysis accepted; forbidden/allowed `NoOutcome`; live type with analysis-only rejected; live with runtime binding accepted; callback rejection propagates. |
| Boundary values | Kind id empty/nonempty; version zero/positive; no outcome versus one outcome; analysis-only versus runtime usage. |
| MC/DC | `NoOutcome` and permission independently control the first gate; live intent and usage independently control the second; callback is an independent gate. |
| Property-based | Sixteen generated combinations of outcome, permission, live intent and usage (seed 3145). |
| Mutation | Green baseline and 3/3 targeted mutants killed by pytest failures: permit every `NoOutcome`, permit offline live binding, skip family validator. |

## Verification

- Focused family-gate tests: 9 passed (seed 3145).
- Full V3 suite: 4,606 passed (seed 3145).
- Ruff lint/format, mypy on 253 sources and `git diff --check` passed.
- No live HA test or active learner generation.
