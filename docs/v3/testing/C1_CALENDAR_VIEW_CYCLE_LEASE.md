# C1 calendar view cycle lease — 2026-10-23

Contract: planning `0ca57a3`, Layer 0 §4.1. The `Layer01CycleRunner`
exposes a `FrozenCalendarView` only while its exact lease remains active
and after the lease's intake barrier has been captured. The view is frozen
from staged requirements and process-local timeline snapshots at that
barrier. It cannot silently capture its own barrier, so later input cannot
be included by changing call order. The owner of the full cycle still has
to pass the view to its decision snapshot; this step adds no HA I/O.

Five-method evidence:

- **Decision table:** before barrier rejected, after barrier succeeds,
  completed lease rejected.
- **Boundaries:** one exact barrier object is retained by the view; even a
  failed calendar read has a frozen status after its first refresh attempt.
- **MC/DC:** active-lease and captured-barrier gates are independently
  necessary before the view can be frozen.
- **Property based:** existing generated empty-cycle and frozen-view order
  properties continue to pass through the runner and view owners.
- **Mutation:** selected mutants killed for skipping the active-lease gate
  and for auto-capturing the barrier.

Focused runner/view 12 and full V3 3,543 passed with seed 3145 and the
session-local Hypothesis no-deadline profile (two pytest rewrite warnings).
After mutation probes, a stale bytecode cache briefly loaded a mutant in
the full suite; removing generated `.pyc` files restored source/bytecode
agreement, and the suite then passed. Ruff lint/format, mypy 165 sources
and diff check passed.
