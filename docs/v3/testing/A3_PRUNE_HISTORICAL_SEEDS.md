# A3 — historical baseline seed-reference pruning, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §§4.3/4.4/4.6.
`PruneHistoricalBaselineSeeds` removes an older per-key/per-epoch seed
reference only when a later valid seed for the same key exists and that
later seed is at or before the staged 14-day-or-longer supported-read floor.
Both seed references are validated against exact committed facts or durable
pruning proof before deletion. The newest historical reference remains;
missing/corrupt older proof aborts. The global reader can then use the later
seed to end the older epoch's gap for supported windows. An unsupported old
window may become conservatively incomplete, never falsely complete.

| Technique | Evidence |
|---|---|
| Decision table | No later seed or floor before it keeps the old reference; a valid later seed at/before the floor permits removal. |
| Boundary values | Floor exactly at the later seed permits removal; one instant earlier does not. |
| MC/DC | Later seed presence and supported floor independently control deletion. |
| Property | Hypothesis seed 3145 varies the supported floor across the later seed and verifies deletion iff it reaches that instant. |
| Mutation | `mutation_prune_historical_seeds.py`: 3/3 selected mutants killed (equal floor, absent superseding seed, current time used as floor). |

Focused global coverage suite: 20 passed. Full V3 2,996 passed (seed 3145);
mypy 101 sources, Ruff lint/format and diff check passed.
