# A3 — later epoch seed closes earlier unseeded state coverage, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §4.6. A failing regression
showed that an older closed overflow epoch with no seed for a state key
continued to mark that key incomplete forever, even after a later epoch
durably acknowledged a fresh seed. The global history reader now searches
the current and subsequent epochs for the first valid historical seed of
that key. A later seed ends the earlier unseeded interval at its own instant;
the later epoch's global interval still contributes its independent loss.
Each candidate seed retains the exact ledger/fact or pruning proof checks.

| Technique | Evidence |
|---|---|
| Decision table | Earlier unseeded plus later unseeded remains incomplete; a later seed makes reads from its instant complete; prior interval remains incomplete. |
| Boundary values | Later seed instant is the exclusive end of the uncovered gap. |
| MC/DC | Global closure and per-key later seed independently control coverage. |
| Property | Hypothesis seed 3145 varies the later seed instant from 31–40; the interval before it is incomplete and the interval from it is complete. |
| Mutation | `mutation_global_queue_coverage.py`: 8/8 selected mutants killed, including one that ignores subsequent epochs. |

Focused global coverage suite: 18 passed. Full V3 2,994 passed (seed 3145);
mypy 100 sources, Ruff lint/format and diff check passed.
