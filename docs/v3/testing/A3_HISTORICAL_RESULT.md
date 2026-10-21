# A3 — typed historical result composition, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §§4.1/4.3/4.4.
`assemble_historical_result` takes one bounded request, its exact required
state/event stream set, committed selected records, effective type floors,
stream early-pruning markers, source-age gaps and four other request-scoped
observation coverage inputs. It assesses retention and source availability
separately, combines all observation reasons and earliest missing instant,
and returns the specified `HistoricalReadResult` shape. A state predecessor
is a retained fact in the result, never an inferred synthetic observation.
Missing stream selection, floor, predecessor or trusted metadata cannot
produce an optimistic complete result. This is a pure composition; the
SQLite owner still must read every input in one transaction and bind its
pending-boundary proofs.

| Technique | Evidence |
|---|---|
| Decision table | Complete/truncated retention; complete/incomplete process, clock, queue, global and source inputs; present/missing state predecessor; exact/omitted required stream. |
| Boundary values | A marker exactly at predecessor time truncates; unavailable predecessor at request start blocks observation; same-instant transitions retain append order. |
| MC/DC | Retention marker changes retention without changing observation; source gap changes observation without changing retention; process/global gaps contribute independently. |
| Property | Hypothesis seed 3145 varies 1–6 same-instant state records; append order survives flattening into the typed result. |
| Mutation | `mutation_historical_result.py`: 4/4 selected mutants killed (ignored early marker, source coverage, predecessor or required stream). |

Focused suite: 7 passed.
Full V3: 2,976 passed (seed 3145); mypy 97 sources, Ruff lint/format and
diff check passed.
