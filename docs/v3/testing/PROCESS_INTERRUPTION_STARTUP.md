# Hard-crash process interruption at startup

Owning contract: planning Layer 0 §4.4 and CA4-117 at `9b93c16`. This is a
hard-crash opening slice. It does not implement an orderly-stop marker, a fresh
intake closure, or a historical read adapter.

`OpenHardCrashInterruption` reads the last **durable** watermark and inserts the
process gap in one SQLite transaction. An absent watermark produces a null start,
which means continuity metadata is unknown; no current time is invented. One
open-slot constraint and exact replay preserve the original start across failed
restarts. `StartupInterruptionGate` remains unavailable until its exact writer
attempt settles successfully after COMMIT. A failed or uncertain write keeps the
gate closed; a post-COMMIT lost acknowledgement is reconciled by replaying the
same open row. The future historical read adapter must require the gate and
treat a null start as unknown. No read path is wired yet.

The integrated CA4-117 storage test closes the old global epoch, loses a later
item before its new opening, reopens the database, and durably opens a process
interruption from the earlier watermark. The database contains no new global
epoch in that crash window; the interruption conservatively covers its loss.

## Five-method evidence

| Technique | Cases |
|---|---|
| Decision table | Existing open row vs none; watermark present/absent/invalid; writer pending/rollback/COMMIT/lost acknowledgement. `test_hard_crash_opening_uses_last_durable_watermark_and_replays`, `test_missing_watermark_stays_unknown_even_if_later_watermark_appears`, `test_invalid_stored_watermark_rejects_without_opening`, both `test_gate_*` cases. |
| Boundary value analysis | No watermark vs first watermark; exact replay vs new opening; generated watermark seconds 0–100 and later advancement; malformed neither-open-nor-closed row rejected by SQLite. |
| MC/DC | `OpenHardCrashInterruption`: the open-row condition independently changes insert vs replay; watermark presence independently changes known vs unknown start. `StartupInterruptionGate`: active attempt and already-ready state each independently refuse dispatch; failed and successful completions change readiness. |
| Property-based testing | `test_generated_watermark_is_never_shifted_forward_on_restart` uses Hypothesis seed 3145 and shrinking over seconds 0–100; advancing the watermark after the opening cannot move the gap's original start. |
| Mutation testing | `tests/v3/mutation_process_interruption.py` isolates four mutants: forget the watermark, duplicate an opening on restart, accept failed COMMIT, forget the durable gate result. All four were killed. |

The initial regression test failed at collection because the SQL opening module
did not exist. Focused process/global-closure tests: 33 passed. Full V3 suite,
Ruff, mypy and diff-check results are recorded in `WORKING_CONTEXT.md`.
