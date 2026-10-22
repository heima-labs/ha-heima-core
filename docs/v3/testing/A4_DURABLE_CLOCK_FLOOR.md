# A4 durable clock floor and restart matrix — 2026-10-22

Planning `23d3e9d`, Layer 0 §§3.5, 4.1, 4.4 and A4 plan. Startup reads the
largest committed cycle or observation instant on the dedicated SQLite
worker after opening the process interruption. One shared `CycleClock` receives
that floor before any cycle or periodic comparison. Sources are cycle commit
markers, continuity watermark, process opening/closure, orderly stop, clock
and source-age gap boundaries, stream/global queue-loss boundaries, and
global-loss closure intake. Retention cutoffs and configuration effective
times do not assert an observed cycle and are excluded. Malformed selected
boundaries fail startup instead of silently lowering its floor.

Decision table: no durable instant → unseeded clock; one source → that
instant; several sources → greatest instant; wall below/equal/above floor →
first cycle at floor plus 1 µs / floor plus 1 µs / wall; wall more than one
second below floor → backward discontinuity; invalid candidate → startup
failure. Boundary tests include empty tables, every source independently,
equal floor and a two-second regression. The selection decision's independent
conditions are covered by no row, first candidate, lower candidate and
higher candidate; the nullable-row decision is covered by empty aggregate,
absent singleton and present singleton. A seeded Hypothesis property varies
one to twenty cycle markers and a watermark: the floor is a committed
candidate and no candidate exceeds it. Four targeted semantic mutants
(omitted cycle marker, omitted clock gap, reversed maximum and removed
validation) were killed by the focused suite.

Crash/restart matrix: SIGKILL before clean-marker COMMIT rolls the marker
back; after COMMIT consumes it once; after startup-opening COMMIT it cannot
be consumed again. SIGKILL before observation-stop COMMIT uses the last
watermark as the next interruption start; after COMMIT it uses the stop.
Unclean restart reuses the open interruption. Clock checks cover first cycle
below/equal/above the durable floor; earlier clock tests cover forward and
backward correction while the floor holds. Shutdown tests cover empty and
busy drain, incomplete producer proof and failed stop/marker writes. This is
an isolated persistence and lifecycle matrix; no active HA producer has yet
established a complete source inventory.

Focused tests: 45 passed. Full V3 suite: 3,101 passed with
`PYTHONHASHSEED=3145`. Four targeted mutants killed; mypy 110 sources,
Ruff lint/format and diff check passed.
