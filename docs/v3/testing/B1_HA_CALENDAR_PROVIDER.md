# B1: HA calendar provider extraction — 2026-10-23

Contract: planning `0ca57a3`, Layer 0 §3.4.1. `HACalendarProvider` calls HA's `calendar.get_events` asynchronously, parses the returned ISO date/datetime fields into raw event bounds, and replaces one registered `CalendarTimeline` snapshot. The 2026.6.3 isolated HA container's `async_get_events_service`, `_list_events_dict_factory`, and `_event_dict_factory` were inspected directly to confirm service arguments, per-entity `events` response, and ISO serialization. One bad event becomes a timeline diagnostic; a failed call or malformed response marks the entire entity snapshot failed. Cancellation is not swallowed.

Five-method evidence:

- **Decision table:** valid response with timed/all-day events → ready; bad event plus valid sibling → ready with one diagnostic; absent entity/list or service exception → failed; invalid query/entity → rejected before I/O.
- **Boundaries:** positive versus zero interval, local-midnight all-day start and exclusive end, UTC `Z` timed input, refresh failure after a successful snapshot.
- **MC/DC:** provider success, response shape, and event validity independently govern ready/failed/diagnostic outcomes.
- **Property based:** generated 1–28-day all-day spans preserve the exclusive local civil end through UTC normalization.
- **Mutation:** three selected mutants killed: wrong HA service, stale snapshot retained after failure, and discarded valid sibling.

Focused 8 and full V3 3,356 passed with seed 3145 and the session-local Hypothesis no-deadline profile; Ruff lint/format, mypy 143 sources and diff check passed. This adapter still needs asynchronous change/boundary scheduling, a live calendar entity probe, and activation under a validated generation.
