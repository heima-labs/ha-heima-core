# C1 declared-context calendar requirements — 2026-10-23

Contract: planning `0ca57a3`, Layer 0 §4.1 and Layer 2 §2.9. The
`CalendarViewRequirement` contract validates one staged `calendar.*` entity,
a stable requirement id and a positive finite `Window`. The declared-context
candidate contributes one requirement per source/entity pair, with a
one-hour horizon for guest stay and a 14-day horizon for planned absence.
Requirement ids include the source category and calendar id so both facts
can use the same calendar independently. This is a declaration for the
future frozen view; cache prefetch, intake-barrier freezing and the two
declared-context result policies remain open.

Five-method evidence:

- **Decision table:** both categories on the same calendar yield separate
  requirements; a non-calendar entity and absent horizon are rejected.
- **Boundaries:** the guest horizon is exactly 3,600 seconds and the absence
  horizon exactly 1,209,600 seconds; both are positive and finite.
- **MC/DC:** requirement id, calendar entity and horizon validate
  independently; source category independently selects the correct horizon.
- **Property based:** generated canonical calendar inventories retain their
  exact entities through staging.
- **Mutation:** selected mutants killed for assigning either category the
  other category's horizon.

Focused 9 and full V3 3,538 passed with seed 3145 and the session-local
Hypothesis no-deadline profile (two pytest rewrite warnings). Ruff
lint/format, mypy 164 sources and diff check passed.
