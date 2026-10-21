# A3 — source-age gap pruning, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §4.4 and Layer 2 §3.2.
`PruneSourceAgeGaps` uses the staged 14-day-or-longer retention window for
each state type and removes only closed gaps whose exclusive closing instant
is at or before the supported-read floor. It refuses unacknowledged pending
boundaries, orphan/reversed gaps and binding mismatches. A durable per-stream
high-water floor is advanced in the same transaction as deletion. The reader
marks any request beginning before that floor as untrusted, including after
restart or a later longer retention declaration. Open and other-stream gaps
remain intact.

| Technique | Evidence |
|---|---|
| Decision table | Closed old gap removed; newer, open and other-stream gaps retained; pending boundary blocks pruning. |
| Boundary values | Closing exactly at the floor can be removed; a read beginning at the floor remains trustworthy, while an older read is unknown. |
| MC/DC | Closing, floor comparison, stream scope and pending acknowledgement independently change deletion/admission. |
| Property | Hypothesis seed 3145 varies a gap closing from 1–10 seconds at a fixed floor and checks deletion plus old-read distrust. |
| Mutation | `mutation_prune_source_age_gaps.py`: 3/3 selected mutants killed (equal closing, forgotten pruning floor, pending boundary ignored). |

Focused source-age suite: 10 passed. Full V3 and static gates: see final
checkpoint in `WORKING_CONTEXT.md` for this block.
