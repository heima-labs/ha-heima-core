# A2 critical review — 2026-10-20

Reviewed clean implementation `f9f7ad7` against planning `e92234c`, Layer 0
§§4.2, 4.4 and 4.6 and their registry dependencies. Inspected the shared
queue, three cycle owners, accounting inventory, SQL compositor and durable
watermark primitive, including their call sites and focused tests.

| Risk checked | Evidence and conclusion |
|---|---|
| Uncharged cycle marker or partial successful cycle | Markers share the queue byte budget; the SQL compositor binds leased originals to atomic cycle writes. No mismatch found. |
| In-flight eviction and uncertain receipt | The owner retains original attempts, probes exact/absent, and settles only the matching receipt. A later cohort cannot erase an earlier loss declaration. No mismatch found. |
| False completeness after loss | Discarded obligations resolve only with a written loss declaration; a lost continuity boundary needs global coverage. The corrected `F-L0-06` rule agrees. No mismatch found. |
| Unbounded predecessor proof chain | The owner settles an exact uncertain prefix before its later cohort and releases the committed predecessor chain. No growing owner chain found in the reviewed path. |
| Recovery baseline | Seeds require the original retained fact and current global invalidation and are matched in SQL. No stale baseline promotion found. |

**Scope boundary:** these are storage and coordinator mechanisms, exercised by
isolated owners. No production HA cycle runner calls the owners yet. The
complete producer inventory, health-snapshot publication and orderly stop are
A1/A4 integration duties; the historical reader and recurring watermark owner
are A3. The existing `AccountingInventory` explicitly requires its coordinator
to supply truthful `inventory_complete` and producer-blocker evidence; A3 must
not set those optimistically. The known synchronous mass-eviction latency
limitation remains accepted for later HA/slower-hardware measurement.

**Result:** no concrete A2 mechanism defect found in this bounded critical
review. A2 can close as the storage mechanism dependency for A3; this does not
claim live integration or performance certification. Full V3 suite:
`PYTHONHASHSEED=3145 .venv-v3/bin/python -m pytest -c pytest-v3.ini tests/v3 -q`
— 2,854 passed. No new source code, mutation run, live HA test or hardware
benchmark was performed in this review.

**Addendum, 2026-10-21:** A3 historical-read design found a missed A2 proof
gap: the current-only baseline index overwrote prior epochs' seed references.
It did not invalidate current baseline recovery, but it prevented specified
historical per-key coverage from regaining completeness after older global
epochs. The correction and tests are in
[`A2_HISTORICAL_BASELINE_PROOF.md`](A2_HISTORICAL_BASELINE_PROOF.md). The
original review result above is therefore superseded for historical seed
provenance; no uncorrected defect is asserted by that review.
