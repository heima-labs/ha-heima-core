# A4 Recovery cycle boundary — 2026-10-22

Contract: planning `0ca57a3`, Layer 0 §§7.1–7.4 and §13. `HARecoveryCycle` stages the current bounded critical projections, freezes one `FrozenRecoveryView` at the input barrier, and writes a return to `normal` through the serialized immediate checkpoint path. It supplies only the last successfully settled target snapshots that survived all generation cutovers. Target updates queued for the 60-second tick remain invisible as historical recovery baselines. The full current evaluation explicitly calls `complete_reconciliation` with the latest frozen view after its result commits; stale views cannot complete a newer cycle's episode.

Five-method evidence:

- **Decision table:** power and settling views expose no target; the first normal view exposes the old durable target and writes the critical checkpoint immediately; a newer unflushed target stays queued for the periodic tick; the subsequent tick makes it durable. A cadence bound to a different checkpoint owner is rejected before the cycle opens.
- **Boundary values:** one power sensor, one Actuator channel, one durable target, one changed target pending in memory, the 120-second settling boundary and the next periodic checkpoint.
- **MC/DC:** state normal independently controls immediate write and baseline exposure; durable versus staged target source independently changes the baseline value; latest-view identity independently controls reconciliation completion.
- **Property based:** the seeded CA4-151/152 generated intake and threshold properties cover classification; this integration test covers the cycle-barrier-to-SQL ordering.
- **Mutation testing:** selected mutants omit the immediate normal checkpoint, accept a stale reconciliation view, expose an unflushed target or accept the wrong cadence owner; all are killed.

The active HA evaluator still needs to call this boundary after fresh intake, pass its frozen view to Layer 5, and invoke completion only after its full result commit. The Layer-5 authority filter and proposal producer remain separate work.

## Lazy baseline read addendum — 2026-10-22

The cycle owner accepts a target snapshot supplier and calls it only when the classification is `normal` with a pending power episode ready for reconciliation. Startup, degradation, settling and later normal cycles after completion do no target traversal. This keeps CA4-151/152's classification work constant in the common case while still copying the required baseline once for the reconciliation view.

Five-method evidence: the decision table is provider call on ready versus no call on each non-ready state; boundary cases include power, settling, first normal and normal after completion; the readiness predicate alone changes whether the provider is called; the existing seeded threshold properties cover state selection; a selected mutation calls the provider every cycle and is killed by the call-count regression. Updated gate totals are in the working context.

## Generation cutover completion fence addendum — 2026-10-23

The boundary records the observation set used to capture its latest view and rejects reconciliation completion if either the cycle owner or checkpoint owner has since changed sets. This prevents a committed C1 generation cutover between capture and completion from reconciling a prior-generation episode.

Five-method evidence: the decision table accepts only the latest view with both owners on its captured set; the boundary cases change the cycle owner alone, checkpoint owner alone, and both after a pending normal view; each side independently changes the compound guard while the other remains fixed (MC/DC); the existing generated intake and threshold properties continue to cover the view's state; a selected mutant removes the generation guard and is killed by the regression. The new test failed on the prior implementation because completion incorrectly succeeded. Focused and full-suite totals are in the working-context checkpoint.
