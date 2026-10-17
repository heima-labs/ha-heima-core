# Durable orderly observation stop

Owning contract: planning Layer 0 §4.4 at `9b93c16`. This is the observation
stop used to start the next process interruption. It is separate from §4.1's
single-use `CleanShutdownMarker` for previous-cycle hydration.

`compose_orderly_observation_stop` accepts only an inventory-issued
`OrderlyDrainProof` and a run identity. Its SQLite write stores the final
observation instant and process-local sequence in one slot, only when no
process interruption is open and the instant is at least the last durable
watermark. An exact retry is a no-op; a different stop conflicts.

`OpenStartupInterruption` reads and consumes that slot in the **same**
transaction that inserts the next open process gap. A valid stop at or after
the watermark becomes the gap start. Missing, malformed or stale stop metadata
falls back to the hard-crash watermark; absent watermark remains unknown. A
rollback preserves the stop for the next attempt. A lost post-COMMIT ACK finds
the existing open gap on replay, with the stop already consumed. An open gap
and unconsumed stop together are rejected as inconsistent. The earlier
`OpenHardCrashInterruption` name remains an internal alias for existing callers.

The real HA lifecycle is not wired: its owner must freeze all producers,
complete the drain, dispatch the stop before shutdown, and run startup opening
before historical completeness can be published. A later watermark makes a
stale stop ineligible; a post-stop fact write without a watermark would violate
the frozen-admission owner contract, which is not yet integrated.

## Five-method evidence

| Technique | Cases |
|---|---|
| Decision table | Stop absent/valid/stale; watermark absent/present; open gap absent/present; exact/different replay; stop/opening rollback versus COMMIT. |
| Boundary value analysis | Stop before, exactly at, and after a durable watermark; the first startup consumes the one slot; repeated startup reuses the same open gap. |
| MC/DC | Stop validity and watermark comparison independently select the start; open-gap presence independently rejects recording; exact identity independently selects replay versus conflict. |
| Property-based testing | Twenty generated watermark seconds check a stop one second earlier rejects and an equal stop is accepted and used at restart, seed 3145. |
| Mutation testing | Four new semantic mutants ignore the stop, retain it after opening, prefer a stale stop or allow recording over an open gap; all killed. Existing eleven process-gap mutants also killed. |

The initial regression was red at import because the stop composer did not
exist. Full V3 suite: 2,400 passed, seed 3145; process-gap mutations 15/15
killed. Ruff, format, mypy on 61 sources, and diff check passed. No live HA
test ran.
