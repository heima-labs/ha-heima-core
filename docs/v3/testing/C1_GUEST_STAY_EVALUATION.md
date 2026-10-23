# C1 guest-stay evaluation — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §2.9. The pure evaluator reads only
the staged guest-stay category's active windows from a `FrozenCalendarView`
and currently active panel declarations. A matching active calendar window
uses the staged default guest rooms; active declarations contribute their
own rooms, dropping any Room removed by the current generation. Rooms are
unioned in canonical order. A failed configured calendar makes the result
unavailable unless an active panel declaration independently establishes
the stay. A future-only window never activates the value. Matching calendar
windows with an empty default room set still produce `active=True`.

`HouseholdDeclaration` validates its stored shape and interval. Command
authorization, revision compare/save and the planned-absence calculation
remain outside this pure evaluator.

Five-method evidence:

- **Decision table:** active match, future-only event, no calendar source,
  failed calendar with and without an active panel, ended panel, and empty
  default room list; calendar and panel room union in canonical order.
- **Boundaries:** declaration end equals cycle instant and is inactive;
  an active calendar interval contains the instant; future start does not.
- **MC/DC:** calendar failure and active-panel presence independently decide
  availability; calendar match and panel presence independently decide
  activity.
- **Property based:** generated panel presence determines availability
  when the configured calendar has failed.
- **Mutation:** selected mutants killed for ignoring failure, ignoring the
  panel override and inferring activity from nonempty room ids.

Focused guest-stay/context 16 and full V3 3,550 passed with seed 3145 and
the session-local Hypothesis no-deadline profile (two pytest rewrite
warnings). Ruff lint/format, mypy 166 sources and diff check passed.
