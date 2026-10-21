# A3 — ordinary time pruning, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §§4.0/4.3 and Layer 1 fact/time
shape. `PruneExpiredFacts` runs only as background storage work. For each
staged type, it validates committed fact bytes, cycle marker and durable
stream kind, finds the latest state per `FactIdentityKey`, deletes older
records before that type's 14-day-or-longer cutoff, and advances the durable
cutoff in the same SQLite transaction only if a deletion occurs. A stable
state's only record survives regardless of age. Events have no latest
exemption. The operation neither performs the 50,000-record count ceiling
nor the 512 MiB global watermark; those need early-pruning markers.

| Technique | Evidence |
|---|---|
| Decision table | Latest/superseded state, expired/current event, old/current instant, matching/conflicting kind, deletion/no deletion. |
| Boundary values | A state stable beyond the window survives; the last of two same-instant appends survives; cutoff is stored at the exact 14-day boundary. |
| MC/DC | Age, state-latest exemption and event kind each independently change deletion; a conflicting kind fails before deletion. |
| Property | Hypothesis seed 3145 varies 1–5 expired state transitions; precisely the latest remains. |
| Mutation | `mutation_time_pruning.py`: 4/4 selected mutants killed (evicted latest, retained old event, omitted durable cutoff, trusted wrong kind). Direct cutoff-row assertion was added after the third mutant exposed a test masking error. |

Focused suite: 6 passed.
Full V3: 2,959 passed (seed 3145); mypy 93 sources, Ruff lint and diff
check passed. Ruff format check passed after formatting one test assertion;
the focused six tests passed again after formatting.
