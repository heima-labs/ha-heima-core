# C1 CA4-159 — Layer 3 exact event-source staging

Planning authority: read-only planning worktree `b74eb49`, Layer 0 §4 and §13; Layer 3 §4.2. Scope: pure `FactSlot` event resolution, `EventOccurrenceAnchor` filter staging, and `EventWindowOutcome` staging. This does not admit a full `SampleBinding`, read history, classify coverage, or schedule sampling.

## Regression and decision table

`tests/v3/runtime/test_learning_event_staging.py` failed at collection before implementation because the event stager modules did not exist. It then failed at the exact-inventory boundary until Layer 0 composition exposed `event_declarations`, `event_claims`, and `event_by_key`.

| Type claim | Exact event declaration | Slot location | Outcome |
| --- | --- | --- | --- |
| event | yes | declared room | resolved to declaring owner |
| event | no | registered room | rejected; no event stream may be inferred from type alone |
| event | yes | another registered room or casa | rejected |
| state | state declaration | registered room | rejected as wrong persistence kind |
| absent | absent | registered room | rejected |

Both event anchor and event window outcome are tested against absent exact declarations. A direct `ResolvedFactSlot` or staged-result construction is rejected.

## Five techniques

- **Decision tables:** table above and the two allowed event-window result modes (`occurred`, `count`) versus unsupported values.
- **Boundary value analysis:** a registered room without event declaration, an unregistered room, `Window(1)` through one day, a forged zero-second `Window`, invalid filter value and mutable filter input.
- **MC/DC:** event result validates primitive `str` and membership separately: valid string, unsupported string, and a `StrEnum` equal to `"occurred"` exercise the two predicates independently. The exact-claim `or` guard's mismatched-owner branch is unreachable from a valid composed inventory because Layer 0 rejects it at composition.
- **Property-based testing:** Hypothesis ranges all positive integer durations from one second to one day and checks the staged horizon is preserved.
- **Mutation testing:** four targeted temporary edits were restored after each run. Removing the exact-declaration guard, persistence-kind guard, result enum guard, and filter detachment all failed the event test file (5, 1, 4, and 2 failures respectively).

Focused verification: `pytest -q -c pytest-v3.ini tests/v3/runtime/test_learning_event_staging.py tests/v3/runtime/test_learning_fact_slot.py` passed 34 tests. Ruff lint and format checks passed for all four changed Python files; mypy passed for the three source files. The primary agent owns the full V3 suite, final gate and checkpoint.
