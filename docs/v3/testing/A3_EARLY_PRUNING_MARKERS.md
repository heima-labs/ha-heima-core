# A3 — durable early-pruning markers, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §4.3. The per-stream marker
contains the latest **evicted fact instant**, never maintenance time.
`EarlyPruningWrite` preserves the maximum instant across exact replays and
out-of-order evictions. It requires a durable stream binding and is designed
to compose in the same transaction as the corresponding fact deletion.
`ReadEarlyPruningMarkers` checks each required binding and returns an absent
marker separately from an untrusted metadata floor. It is partial evidence
for `assess_retention_coverage`; it does not calculate the effective time
floor or authorize pruning.

| Technique | Evidence |
|---|---|
| Decision table | State/event stream, marker absent/present, bound/unbound, trusted/untrusted metadata floor, older/newer/replayed eviction. |
| Boundary values | A marker at exactly the predecessor time remains relevant; the stored high-water instant does not decrease after an older eviction. |
| MC/DC | Missing binding and untrusted floor independently prevent a trustworthy read; absent marker with trusted floor remains distinct. |
| Property | Hypothesis seed 3145 writes 1–8 varying eviction instants; the stored instant equals their maximum. |
| Mutation | `mutation_sqlite_retention_markers.py`: 3/3 selected mutants killed (marker moved backwards, unbound write accepted, unproven floor trusted). The first mutant exposed a test masking error that was corrected before the gate. |

Focused suite: 5 passed.
Full V3: 2,947 passed (seed 3145); mypy 90 sources, Ruff lint/format and
diff check passed.
