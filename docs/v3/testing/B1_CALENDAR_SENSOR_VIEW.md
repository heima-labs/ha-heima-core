# B1: frozen calendar Sensor view — 2026-10-23

Contract: planning `0ca57a3`, Layer 0 §§3.4.1/4.1 and Layer 2 §3.1. `freeze_calendar_sensor_inputs` copies the declared calendars' `active_now` results at one cycle boundary. A failed or never refreshed calendar yields no raw input; a successful empty refresh yields an empty window tuple. `HASensorReader` consumes the frozen `read` port, never calling the HA State registry for a calendar binding. Later provider refreshes cannot change the cycle's view.

Five-method evidence:

- **Decision table:** failed → absent; ready empty → present empty; ready active → present windows; undeclared → rejected.
- **Boundaries:** one `when` is validated for the whole view; a refresh immediately after freezing changes only the next view, and the integration test keeps the original Sensor reading.
- **MC/DC:** ready status and declared membership independently determine whether a raw input is available or rejected.
- **Property based:** for 0–12 active windows, the frozen active count survives a replacement with an empty provider response.
- **Mutation:** three selected mutants killed: treating failed as ready, losing active windows at capture, and silently accepting an undeclared entity.

Focused 5 and full V3 3,348 passed with seed 3145 and the session-local Hypothesis no-deadline profile; Ruff lint/format, mypy 142 sources and diff check passed. The asynchronous HA provider adapter and event/boundary scheduling remain separate B1 work; this view alone does not establish a current provider snapshot.
