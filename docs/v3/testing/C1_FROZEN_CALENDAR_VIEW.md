# C1 frozen calendar view — 2026-10-23

Contract: planning `0ca57a3`, Layer 0 §4.1. `freeze_calendar_view` reads only
the process-local `CalendarTimeline` after an initial refresh attempt for
each staged entity. It freezes `active_now` and `upcoming_starts_within` at
the exact `CycleInputBarrier.when`, keyed by requirement id. A failed read
remains failed. Later cache changes cannot alter either frozen result. The
SHA-256 fingerprint covers canonical sorted requirement ids, statuses,
refresh instants and their active/upcoming windows. Undeclared ids cannot
be read, and a duplicate id rejects the view. The surrounding cycle owner
must still call this at its intake barrier and attach it to the later
decision snapshot; this helper makes no HA I/O or durability claim.

Five-method evidence:

- **Decision table:** ready cache, failed cache after a refresh attempt,
  uninitialized cache, duplicate requirement and undeclared read.
- **Boundaries:** a two-day future window is visible through the 14-day
  requirement but outside the one-hour requirement; an active event is
  separate from upcoming starts.
- **MC/DC:** initial-refresh gate and requirement-id uniqueness independently
  gate freezing; each requirement's own horizon selects its future slice.
- **Property based:** permuting the requirements preserves the fingerprint
  because the canonical projection is sorted by id.
- **Mutation:** selected mutants killed for skipping the initial-refresh
  gate, ignoring the staged horizon and using a constant fingerprint.

Focused frozen-view/timeline 12 and full V3 3,542 passed with seed 3145 and
the session-local Hypothesis no-deadline profile (two pytest rewrite
warnings). Ruff lint/format, mypy 165 sources and diff check passed.
