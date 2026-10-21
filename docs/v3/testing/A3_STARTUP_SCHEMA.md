# A3 — startup staging of historical schema, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §§4.1/4.3/4.4/4.6.
A failing startup test first showed that the HA writer staged A2 tables but
omitted A3 history lookup, retention and source-age tables. Startup now
creates the expression index, source-age boundary and pruning-floor tables,
type pruning cutoff and stream early-pruning tables in its existing atomic
schema transaction. Its required-schema inventory includes these and the
historical seed ledger, so restart restores missing tables or the index
before opening/using the process gap.

| Technique | Evidence |
|---|---|
| Decision table | Fresh startup stages all A3 objects; restart restores each missing table and a missing index. |
| Boundary values | Empty fresh database and one missing object after restart. |
| MC/DC | Missing table versus missing index independently marks schema staging as a write. |
| Property | Existing repeated unclean-start property exercises 1–5 restarts without multiplying the gap. |
| Mutation | `mutation_ha_startup.py`: 8/8 selected mutants killed, including index, source-age and retention-marker omissions. |

Focused startup suite: 23 passed. Full V3 3,003 passed (seed 3145);
mypy 101 sources, Ruff lint/format and diff check passed.
