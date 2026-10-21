# A3 — matched continuity watermark owner, 2026-10-21

**Contract:** planning `e92234c`, Layer 0 §4.4 and §13, with §4.0/§4.3 and
§4.6 dependencies. A 60-second system recurrence must write a durable
watermark only after every accepted fact, independent audit and loss boundary
through the chosen barrier has a matched durable outcome. A declared loss
resolves accounting but never makes the affected historical interval complete.

`ContinuityWatermarkOwner` composes the current `AccountingInventory` prefix
with the existing monotonic SQLite watermark write and serialized writer host.
It keeps the exact original barrier across pre-COMMIT failure or lost COMMIT
receipt, refuses a newer tick until that intent is reconciled, and retires
the accounted prefix only on the matched successful receipt. An empty period
can advance without a fact. The caller still owns the recurring schedule,
complete producer inventory, failed audit-construction blocker and actual
historical gap composition; this owner cannot certify those inputs itself.

| Technique | Evidence |
|---|---|
| Decision table | Pending audit/loss versus both acknowledged; complete/incomplete producer inventory; blocker before/at/after barrier; empty accepted prefix. |
| Boundary values | Blocker equal to barrier versus one minute later; first and second watermark ticks; empty prefix; pre- and post-COMMIT failure. Existing Layer 0 instant tests cover canonical endpoints. |
| MC/DC | The receipt guard rejects wrong result type with correct instant and correct type with wrong instant independently; a valid type and instant passes. The accounting gate's independent inventory and blocker conditions are exercised. |
| Property | Seed 3145 generates accepted audit prefixes with one hole at varying positions; no watermark is written until the missing original receives its own matched receipt. |
| Mutation | `tests/v3/mutation_continuity_watermark_owner.py` killed 4/4 selected mutants: bypass pending prefix, replace uncertain intent, omit prefix retirement and retry without reopening the failed worker. |

Focused suite: 10 passed. Full V3 suite, mypy, Ruff and diff check are recorded
in the following checkpoint. No HA runtime, scheduler, process-kill or hardware
test was run for this slice. The historical reader and remaining A3 coverage
sources are future blocks; this change does not claim A3 completion.
