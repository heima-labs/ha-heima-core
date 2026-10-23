# C1 planned-absence evaluation — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §2.9. The pure evaluator reads the
staged planned-absence category's frozen active and upcoming calendar
windows, adds current panel declarations, collapses exact duplicates and
coalesces overlapping or directly adjacent intervals. It emits an active
value only for the coalesced interval containing the cycle instant. If its
end exceeds the 14-day horizon, the returned end is the horizon end and
`end_beyond_horizon=True`; otherwise the exact end is returned. Upcoming
only intervals produce an inactive value. Any configured calendar read
failure makes the whole result unavailable, even with an active panel
declaration, because the missing source could extend the end. Unrelated
calendar categories never cancel a matching interval.

Five-method evidence:

- **Decision table:** active calendar, adjacent/duplicate intervals,
  upcoming-only window, unrelated category, failed calendar with panel,
  panel-only active interval, and end beyond horizon.
- **Boundaries:** adjacent intervals meet at one instant; a 20-day end is
  capped to 14 days and flagged; future-only starts never activate now.
- **MC/DC:** active containment and matching category independently select
  the current interval; any failed configured source independently forces
  unavailability; end beyond horizon independently controls cap and flag.
- **Property based:** generated future starts from one to ten days never
  mark the cycle instant active.
- **Mutation:** selected mutants killed for omitting adjacent coalescence,
  ignoring a failed calendar and suppressing the horizon flag.

Focused planned-absence/guest-stay 13 and full V3 3,556 passed with seed
3145 and the session-local Hypothesis no-deadline profile (two pytest
rewrite warnings). Ruff lint/format, mypy 167 sources and diff check passed.
