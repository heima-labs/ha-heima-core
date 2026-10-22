# A4 Recovery cycle boundary — 2026-10-22

Contract: planning `0ca57a3`, Layer 0 §§7.1–7.4 and §13. `HARecoveryCycle` stages the current bounded critical projections, freezes one `FrozenRecoveryView` at the input barrier, and writes a return to `normal` through the serialized immediate checkpoint path. It supplies only the last successfully settled target snapshots that survived all generation cutovers. Target updates queued for the 60-second tick remain invisible as historical recovery baselines. The full current evaluation explicitly calls `complete_reconciliation` with the latest frozen view after its result commits; stale views cannot complete a newer cycle's episode.

Five-method evidence:

- **Decision table:** power and settling views expose no target; the first normal view exposes the old durable target and writes the critical checkpoint immediately; a newer unflushed target stays queued for the periodic tick; the subsequent tick makes it durable. A cadence bound to a different checkpoint owner is rejected before the cycle opens.
- **Boundary values:** one power sensor, one Actuator channel, one durable target, one changed target pending in memory, the 120-second settling boundary and the next periodic checkpoint.
- **MC/DC:** state normal independently controls immediate write and baseline exposure; durable versus staged target source independently changes the baseline value; latest-view identity independently controls reconciliation completion.
- **Property based:** the seeded CA4-151/152 generated intake and threshold properties cover classification; this integration test covers the cycle-barrier-to-SQL ordering.
- **Mutation testing:** selected mutants omit the immediate normal checkpoint, accept a stale reconciliation view, expose an unflushed target or accept the wrong cadence owner; all are killed.

The active HA evaluator still needs to call this boundary after fresh intake, pass its frozen view to Layer 5, and invoke completion only after its full result commit. The Layer-5 authority filter and proposal producer remain separate work.
