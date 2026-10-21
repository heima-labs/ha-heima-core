# A3 — obsolete early-pruning metadata, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §4.3. Background
`PruneObsoleteEarlyMarkers` removes a stream marker only after an *applied*
ordinary time-pruning cutoff is strictly later than its evicted fact instant.
For a state stream, the retained latest state must also be newer than the
marker. It validates committed retained facts and durable bindings and
deletes markers in the writer transaction. The current target floor alone
does not prove that older records were pruned.

| Technique | Evidence |
|---|---|
| Decision table | Absent cutoff keeps a marker; applied cutoff later than marker removes event/state markers after real time pruning; protected old state keeps its marker. |
| Boundary values | Cutoff equal to event marker keeps it; transaction is required. |
| MC/DC | With cutoff later, state latest age independently blocks deletion; at equal cutoff, event deletion is independently blocked. |
| Property | Hypothesis seed 3145 varies event marker before a fixed applied cutoff and checks expiry. |
| Mutation | `mutation_prune_retention_metadata.py`: 3/3 selected mutants killed (equal cutoff, protected state, no expiry). |

Focused suite: 4 passed. Full V3 and static gates: see final checkpoint in
`WORKING_CONTEXT.md` for this block.
