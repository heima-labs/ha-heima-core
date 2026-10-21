# A3 — historical seed proof after retention, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §§4.3/4.4/4.6.
The global overflow reader previously required the original seed fact to
remain stored forever. A regression test first failed after ordinary time
pruning removed a superseded seed, despite its historical ledger still
proving the acknowledged baseline. The reader now accepts that ledger when
the seed's cycle marker remains and a durable pruning boundary explains
the fact's absence: an applied type cutoff strictly later than its instant,
or a stream-scoped early-pruning marker at or after it. Present but corrupt
facts, missing cycle markers and unexplained deletion remain unknown.

| Technique | Evidence |
|---|---|
| Decision table | Retained seed valid; time-pruned or count-pruned seed valid with proof; missing without proof and present corrupt seed unknown. |
| Boundary values | Count marker exactly at seed instant suffices; time cutoff must be later. |
| MC/DC | Time cutoff and stream marker independently prove legitimate deletion; absent both fails. |
| Property | Existing seeded boundary property varies seed/query instants over the epoch. |
| Mutation | `mutation_global_queue_coverage.py`: 7/7 selected mutants killed, including three for pruned seed proof. |

Focused global coverage suite: 16 passed. Full V3 2,992 passed (seed 3145);
mypy 100 sources, Ruff lint/format and diff check passed.
