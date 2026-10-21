# A3 — ordered historical maintenance transaction, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §§4.3/4.4.
`MaintainHistory` requires the exact durable stream inventory and staged
per-type retention windows. In one background writer transaction it applies
ordinary time pruning, the per-type count ceiling, the global fact-store
watermark, historical seed-reference pruning, obsolete early-marker pruning
and source-age gap pruning. If source-age boundaries are still pending it
skips only their metadata pruning. An error in a later phase rolls back the
earlier fact deletions and marker updates. It returns typed per-phase results
for diagnostics. HA job scheduling remains with the future host adapter.

| Technique | Evidence |
|---|---|
| Decision table | Time/count both remove eligible old state; source gap metadata removed only with boundary acknowledgement; partial staged inventory rejected. |
| Boundary values | Latest state survives with 1-record count ceiling; old closed source gap ends before supported floor. |
| MC/DC | Pending source acknowledgement changes only source metadata deletion; other pruning still commits. |
| Property | Hypothesis seed 3145 varies the ordinary cutoff from 6–19 seconds; the latest state at 20 always survives. |
| Mutation | `mutation_history_maintenance.py`: 3/3 selected mutants killed (time phase omitted, source phase skipped, partial inventory allowed). |

Focused maintenance suite: 5 passed. Full V3 3,008 passed (seed 3145);
mypy 102 sources, Ruff lint/format and diff check passed.
