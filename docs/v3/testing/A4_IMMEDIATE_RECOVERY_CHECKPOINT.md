# A4 combined immediate recovery checkpoint — 2026-10-22

Planning `0ca57a3`, Layer 0 §§7.3/7.4.1. The existing checkpoint owner
now performs one immediate transaction for its current critical-observation
snapshot and an optional confirmation transition. The confirmation owner
publishes an occurrence or approval token only after that matched transaction
settles. A failed write rolls both parts back and retains the same transition
for exact retry. The same immediate operation with no confirmation handles
the transition back to `normal` when called by the recovery coordinator.
Coalesced recovery-target changes stay pending for the next 60-second tick.

Decision rows: immediate with confirmation commits both partitions;
confirmation failure rolls both back; exact retry succeeds; immediate with
no confirmation still records the critical snapshot; staged target remains
absent until periodic tick. Boundary cases include identical snapshot with
a new checkpoint instant, failed first attempt, retry, and later target tick.
MC/DC varies confirmation presence and SQL success independently. The
Hypothesis confirmation-role and target-coalescing properties from the
adjacent A4 blocks continue to run in the full suite. Two added selected
mutations were killed: omission of the confirmation partition from the
immediate transaction and early flush of coalesced targets. The six selected
confirmation mutations are reproducible with
`tests/v3/mutation_recovery_confirmation.py`.

Focused tests: 10 passed. Full V3: 3,239 passed, deterministic hash and
Hypothesis seeds 3145. The new path is an owner service; live HA cycle
orchestration still must invoke it on return to `normal` and route Layer-5
proposals/responses through the shared ingress and Layer-6 delivery.
