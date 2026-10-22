# A4 cycle resource timing boundary — 2026-10-22

Contract: planning `0ca57a3`, Layer 0 §9/§13. `HACycleResourceTiming` uses the process monotonic and CPU clocks at the first meaningful event accepted into an open cycle and after ordinary evaluation/result commit. More events in the same cycle do not start another sample. An empty or aborted cycle contributes none. The adapter is a call boundary; an active HA evaluator still has to call it at those exact points.

Five-method evidence:

- **Decision table:** empty completed cycle: no clock read/sample; one or several meaningful events: one start/end pair and one sample; aborted meaningful cycle: no completed sample; foreign or closed cycle id: reject.
- **Boundary values:** zero meaningful events, one event, repeated equal-cycle events, 1–20 generated events, active second-cycle attempt, negative id and post-close use.
- **MC/DC:** the `start is None` condition is independently false for second and later events with the same active cycle; the `start is not None` completion/abort decisions are independently exercised by empty and meaningful cycles. The active-cycle identity condition is exercised with current and foreign ids.
- **Property based:** 25 Hypothesis examples with 1–20 meaningful events assert exactly one sample and exactly two readings of each clock, seed 3145.
- **Mutation testing:** isolated-copy `mutation_cycle_resource_timing.py` killed 3/3 selected mutants: start every event, abort instead of recording completion, and count aborted cycles.

Focused 11 passed. Full V3 3,269 passed using the session-local Hypothesis no-deadline profile for existing SQLite timing variability. Ruff lint/format, mypy 133 source files and diff check passed. The adapter does not claim active HA invocation or full-cycle durability by itself.
