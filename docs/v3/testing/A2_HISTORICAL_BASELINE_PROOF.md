# A2 correction — historical baseline proof, 2026-10-21

**Finding during A3 design.** `state_baseline_seeds_v1` keeps only the latest
seed per `(fact_type, Location)`. A second global overflow overwrote the first
epoch's seed reference, so a future historical reader could not prove when
the first key regained coverage after that epoch closed. A current-state
validity check still worked, which is why the earlier A2 review missed this
history contract. Layer 0 §4.4/§4.6 requires historical reads after a closed
global epoch to recover per key once a valid baseline is acknowledged.

**Correction.** The same atomic seed transaction now maintains
`state_baseline_seed_history_v1`, keyed by `(epoch_id, fact_type, where_key)`.
It retains the earliest acknowledged seed for the epoch's current invalidation
generation while `state_baseline_seeds_v1` still points to the newest current
seed. A later invalidation in the same open epoch replaces that generation's
history reference; a subsequent epoch receives its own row. A late earlier
seed may move the historical start back without rolling back current state.
Every reference still requires an exact committed state fact.

| Technique | Evidence |
|---|---|
| Decision table | First/later seed in one epoch; next epoch; advanced invalidation; earlier late acknowledgement; equal-position changed-run collision; transaction failure. |
| Boundary values | Same seed position replay, earlier versus later append order, new invalidation boundary, first seed after invalidation. |
| MC/DC | The historical equal-position guard is exercised with equal/matching, equal/conflicting and different-position seed references; epoch and invalidation decisions have independent cases. |
| Property | Seed 3145 generates ordered pairs of distinct seed cycles; the current index selects the later while historical proof retains the earlier, and exact replay is inert. |
| Mutation | `tests/v3/mutation_historical_baseline_seeds.py` killed 4/4 selected mutants: omit historical write, replace first seed with later, ignore new invalidation and allow identity collision. |

Focused suite: 23 passed. Full V3, mypy, Ruff and diff check are recorded in
the following checkpoint. This records durable references, not a complete
historical reader, live HA run or retention maintenance. A3 must validate
the referenced fact and prune ledger rows only when no supported read can
require the corresponding epoch.
