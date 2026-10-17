# Persisted process interruption history

Owning contract: planning Layer 0 §4.4 at `9b93c16`. The process-scoped
reader is an internal SQL operation prepared through `StartupInterruptionGate`.
It requires a durable current startup opening and evaluates all persisted
process interruptions, including prior restarts. It is not the full
`HistoricalReadResult`: facts, retention, clock, overflow and required-stream
coverage still need their own reader composition.

The current gap comes from the gate's matched settlement state. If a closure
COMMIT happened but its acknowledgement was lost, SQL visibility alone cannot
make the current gap complete. A foreign open row, a missing current row, a
contradictory current closure or malformed persisted boundaries make the
process metadata unknown. Older closed gaps remain incomplete where they
intersect the request; a null older start is unknown only through its closure.
All stored boundaries are validated before clipping. The query streams the
table in ID order and retains only intersecting gaps, so a malformed timestamp
cannot disappear through a lexical SQL range predicate.

An orderly stop still needs a proof that every accepted fact and audit item
through its final barrier was **written**. The present compact inventory
retains an `accounted` range after retirement, which may include declared loss;
it cannot supply that proof alone. No stop marker or HA lifecycle wiring is
claimed in this block.

## Five-method evidence

| Technique | Cases |
|---|---|
| Decision table | Durable gate missing/present; older known/unknown gap; current close confirmed/ACK uncertain; foreign open; malformed stored boundary; trustworthy/untrustworthy external metadata. |
| Boundary value analysis | A closed gap includes its opening and excludes its exact closure instant; generated openings 0–95 seconds; unknown start affects pre-closure reads; a malformed out-of-range text still degrades trust. |
| MC/DC | Current row start and confirmed closure independently validate matching storage; an older row's open slot independently rejects a stale gate; known/unknown start determines gap versus unknown metadata. |
| Property-based testing | Hypothesis generates 20 opening seconds and checks inclusion at the opening and exclusion at the exact closure. Seed 3145. |
| Mutation testing | The process-interruption script targets prior-gap omission, uncertain-current-close trust, foreign-open omission and out-of-range malformed-metadata filtering, in addition to seven opening/closure mutants. |

The prior-restart regression first failed because `history_read` did not exist;
the malformed out-of-range regression first failed with an optimistic complete
result. Full V3 suite: 2,390 passed with seed 3145; targeted mutations 11/11
killed. Ruff, mypy on 61 sources, format and diff check passed.
