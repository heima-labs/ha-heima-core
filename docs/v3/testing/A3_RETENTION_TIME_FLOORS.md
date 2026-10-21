# A3 — effective retention time floors, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §4.3 and exact duration rules
§3.2. The effective per-type target window is at least 14 days and grows
to the longest staged declaration. `effective_retention_floor` subtracts
its canonical decimal duration on the microsecond grid. A durable
`last_cutoff` high-water mark records the latest ordinary time-pruning
cutoff, so a later, longer declaration cannot certify deleted history.
`AdvanceTimePruningFloor` is intended to share a transaction with the
corresponding DELETE. The reader combines the staged requirements with
that durable cutoff at an explicit read instant. This block does not
perform deletion or decide count/global pressure.

| Technique | Evidence |
|---|---|
| Decision table | Default versus shorter/longer requirement; no prior cutoff versus older/newer cutoff; valid versus future cutoff; one versus duplicate fact-type registration. |
| Boundary values | Exactly 14 days; a fractional-microsecond canonical duration; monotonic replay of an older cutoff. |
| MC/DC | Longer requirement and prior cutoff independently control the effective floor; a future prior cutoff and duplicate type independently reject. |
| Property | Hypothesis seed 3145 varies 14–120 day declarations after an earlier prune; the floor never moves behind that cutoff. |
| Mutation | `mutation_retention_time_floors.py`: 3/3 selected mutants killed (ignored longer need, ignored prior prune, moved durable cutoff backwards). |

Focused suite: 6 passed.
Full V3: 2,953 passed (seed 3145); mypy 92 sources, Ruff lint/format and
diff check passed.
