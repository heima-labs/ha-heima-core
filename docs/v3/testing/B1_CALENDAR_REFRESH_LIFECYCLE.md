# B1: calendar refresh lifecycle — 2026-10-23

Contract: planning `0ca57a3`, Layer 0 §§3.4.1/4.1 and Layer 2 §3.1. A per-entity async owner fetches every registered calendar on startup before publishing any calendar-change notification, serializes later provider calls, and refreshes on HA `state_changed`, the next known event boundary, provider retry, or prefetch expiry. HA callbacks are explicitly marked for the event loop. The synchronous Sensor cycle reads only `CalendarTimeline` through its frozen `active_now` view. A zero-upcoming-horizon Sensor uses a bounded one-hour internal query to discover start/end boundaries; it receives no future windows through that Sensor view.

Five-method evidence:

- **Decision table:** startup ready/failed, ready with future event, ready empty, provider failure, change event, unknown entity and closed owner.
- **Boundaries:** one second before a known start/end, subsecond near boundary, positive retry after failure, and one second before the fetched horizon expires.
- **MC/DC:** failed status independently selects retry, known boundary independently precedes expiry, and registered/started/open gates independently allow scheduling.
- **Property based:** generated 2–3,500-second future starts are scheduled one second before the boundary.
- **Mutation:** three selected mutants killed: ignore boundary, skip failed retry, and ignore HA change request.

Focused 15 and full V3 3,371 passed with seed 3145 and the session-local Hypothesis no-deadline profile; Ruff lint/format, mypy 146 sources and diff check passed. In the isolated HA 2026.6.3 lab, a real custom `CalendarEntity` served `calendar.get_events`, the staged calendar Sensor classified its active event, and an HA `state_changed` event caused a second ready refresh (`HEIMA_V3_LAB_CALENDAR_SENSOR_PASS`). The first lab run exposed a thread-unsafe probe callback; it was corrected and the latest run passed without that error.

This establishes B1's calendar extraction path in the lab. A validated C1 generation and D1 cycle still need to own the staged calendar list, horizon authority, fresh intake, and durable producer accounting. The internal prefetch cache must not be exposed as an undeclared upcoming view when composed consumers are added.
