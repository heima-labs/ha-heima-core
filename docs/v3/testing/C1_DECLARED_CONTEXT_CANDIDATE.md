# C1 declared-context calendar candidate — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §2.9. The staged candidate accepts
at most one calendar source for each of `household.guest_stay` and
`household.planned_absence`. Each source has canonically ordered unique
`calendar.*` ids present in the supplied HA snapshot and a nonempty keyword
list. Guest-room defaults are canonically ordered and refer to staged Rooms.
The two sources build independent single-category `KeywordClassifier`s:
one calendar event can match both. This candidate performs no calendar read
and publishes no fact. Layer-0 `CalendarViewRequirement` staging and the
two runtime union policies remain open.

Five-method evidence:

- **Decision table:** valid independent categories, duplicate fact source,
  missing calendar, missing Room, empty calendars/keywords, duplicate or
  noncanonical calendar ids, and blank normalized keyword.
- **Boundaries:** one calendar and one keyword are valid; zero are rejected.
- **MC/DC:** calendar presence and fact-source uniqueness independently gate
  acceptance; default Room membership is checked independently.
- **Property based:** generated distinct canonical calendar ids survive
  staging in exact order.
- **Mutation:** selected mutants killed for accepting an unknown calendar,
  unknown guest Room or duplicate source for one fact.

Focused 8 and full V3 3,537 passed with seed 3145 and the session-local
Hypothesis no-deadline profile (two pytest rewrite warnings). Ruff
lint/format, mypy 163 sources and diff check passed.
