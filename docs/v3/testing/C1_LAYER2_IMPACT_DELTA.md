# C1 Layer-2 producer impact delta — 2026-10-24

Contract: planning `0ca57a3`, Layer 2 §2.5 and Layer 0 §4.7. Comparing two
validated registry candidates now yields a pure Layer-2 delta. A producer is
directly impacted when its id, output address or execution fingerprint
changes. Current-cycle Fusion descendants are impacted in staged DAG order;
previous-cycle self-memory does not form a cross-producer edge. The result
identifies affected state keys, retained output addresses needing a forced
rewrite, obsolete addresses needing a terminal unavailable fact, changed
Actuators, and the zero-tracked presence activation handoff. This is input
to the future cross-layer impact record and cutover; it performs neither.

## Five-method evidence

- **Decision table:** Sensor semantic edit propagates through two Fusion
  descendants; Fusion-only edit has direct impact; display-only edit has none;
  removal closes unclaimed addresses; a replacement at the same address has
  no terminal close; Actuator policy change is tracked separately; zero versus
  tracked Person generations select the initial unavailable handoff.
- **Boundary values:** bootstrap with no prior candidate; zero and one tracked
  resident; a chain of zero through five Fusion descendants; old-only,
  retained and replacement claim addresses.
- **MC/DC:** direct Fusion change with unchanged Sensor and changed Sensor
  with unchanged Fusion separately cause an impacted Fusion; neither change
  yields no impact. The current-cycle reference guard excludes prior-cycle
  self-memory by construction; a Formula self-memory impact test remains with
  the broader Formula binding work.
- **Property-based:** generated DAG chain lengths 0–5 preserve the invariant
  that every descendant is impacted and exactly one plus the chain length
  retained addresses require rewriting; seeded, shrinkable examples.
- **Mutation testing:** suppressing direct detection, DAG propagation,
  terminal closure and Actuator comparison each failed a focused test.
  Probes disabled and purged bytecode.

Focused registry tests: 13 passed. Full V3 suite: 3,634 passed with seed
3145 and no-deadline Hypothesis profile; two benign pytest rewrite warnings.
Ruff lint/format, mypy for 174 source files and diff check passed. No live
HA or composed-generation activation test was run.
