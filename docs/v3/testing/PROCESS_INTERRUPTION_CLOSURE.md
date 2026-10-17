# Durable process interruption closure

Owning contract: planning Layer 0 §4.4 at `9b93c16`. This block closes one
durably opened hard-crash interruption with a `CompleteIntakeEvidence` supplied
by a future HA adapter. That adapter must still establish a **newly completed**
HA read, active generation, and valid source health; the collector alone cannot
certify freshness.

`CloseProcessInterruption` stores the barrier cycle and UTC instant and the
complete intake identity in the same SQLite transaction that clears the open
slot. An exact replay is a no-op; a different intake, changed opening, or newer
open interruption is rejected. A rollback leaves the gap open. The gate publishes
closure only after matched writer settlement, including a replay after a lost
post-COMMIT acknowledgement. Its process-scope coverage projection shows the
open or closed gap; the caller must separately prove the rest of the continuity
metadata exhaustive and durable. A null opening start remains unknown for reads
that touch the pre-closure interval. No HA lifecycle or historical reader is
wired yet; this projection alone does not publish global completeness.

## Five-method evidence

| Technique | Cases |
|---|---|
| Decision table | Open/closed row, exact/different intake, newer open gap, rollback/COMMIT/lost acknowledgement, trustworthy/untrustworthy reader metadata. |
| Boundary value analysis | Intake at opening instant rejected; first later instant accepted; closed barrier separates incomplete before from potentially complete after; null start stays unknown until closure. |
| MC/DC | Open vs closed SQL row selects write/replay; start match, receipt match, and newer open independently affect acceptance; matched success alone publishes gate closure. |
| Property-based testing | Hypothesis generates 20 opening seconds in 0–100 and verifies equality rejection and the first later second's acceptance. |
| Mutation testing | Seven targeted mutants in `mutation_process_interruption.py` killed, including receipt comparison removal, boundary bypass, and closure publication loss. |

The regression was red at collection before `CloseProcessInterruption` existed.
Final suite: 2,386 passed with seed 3145; targeted mutations 7/7 killed. Ruff,
mypy, and diff check results are in `WORKING_CONTEXT.md`.
