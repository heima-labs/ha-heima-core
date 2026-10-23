# B1 prerequisite: Layer-0 calendar timeline core — 2026-10-23

Contract: planning `0ca57a3`, Layer 0 §3.4.1 and Layer 2 §3.1. `CalendarTimeline` stores one process-local per-entity status and raw normalized windows. A successful empty provider response is `ready` with no windows; a failed refresh exposes none even if an older success existed. Timed aware instants become UTC. All-day date bounds use separate local midnights before UTC conversion, preserving DST civil days. Invalid events yield indexed diagnostics while valid siblings remain; valid summaries are unchanged. `active_now` uses `[start, end)` and `upcoming_starts_within` uses the shared exact deadline constructor and `(now, deadline]` for future starts.

Five-method evidence:

- **Decision table:** unrefreshed/failure → `failed`; success with no events → `ready` empty; invalid event plus valid sibling → diagnostic plus valid window; active and upcoming queries return distinct raw subsets.
- **Boundaries:** DST transition all-day day, aware versus naive/mixed timed bounds, equal start/end, non-text summary, exact active start/end and exact upcoming horizon end.
- **MC/DC:** normalized event acceptance requires valid summary, compatible aware bounds and increasing interval, each independently exercised against a valid sibling. Active containment changes at start and end; future inclusion changes at now and horizon end.
- **Property based:** generated adjacent window lengths confirm exactly one window is active at their shared boundary.
- **Mutation:** five selected mutants are killed: UTC in place of local midnight, acceptance of an invalid interval, reuse of an old snapshot after failure, inclusive active end and exclusive upcoming horizon end.

The HA provider adapter and asynchronous refresh/boundary scheduling still need implementation. This pure cache cannot claim a current real calendar snapshot until that adapter records a successful refresh after startup.
