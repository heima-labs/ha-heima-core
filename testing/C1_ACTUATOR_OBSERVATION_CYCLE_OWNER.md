# C1 Actuator observation cycle pairing

Owner: planning `b74eb49b`, Layer 0 §3.5 and §5.1.1.1. `ActuatorObservationCycleOwner` binds exact staged channel-state producers and the exact `actuator.manual_control` claim to one active `CycleLease`, one coordinator allocator and one `LossFreeCycleOwner`. It forwards each accepted state to hot history and the loss-free queue before the next append. For a verified manual changed edge, the existing manual bridge creates the separately authenticated event after its state; both retain the edge's exact `when` and `control_edge_id`, with strictly increasing append orders. The ordinary SQLite cycle batch persists both rows under one commit marker.

The caller supplies already normalized, provenance-verified edges. This owner does not inspect HA objects, authenticate a command, prove a physical origin, or mint edge IDs. It prechecks exact event declarations and both hot-buffer registrations before intake. If state or event forwarding later fails, the owner blocks; the caller must abort the cycle and apply the specified gap/incomplete-history path. A queued state by itself is not a committed pair, and this bridge does not issue a durability receipt.

The end-to-end test exposed three remaining single-instant restrictions in the queue/pending/batch path. They now accept nondecreasing fact instants in one cycle, while preserving strict append order and strictly later instants across cycles. `compose_loss_free_cycle` also accepts fact instants at or before its barrier, while the coordinator is responsible for the lower bound `(previous_when, cycle.when]`. The queue boundary remains at the barrier. `InFlightEvictionOwner` now tracks the latest next-cycle fact instant: an interior-only cycle seals, while even a second fact after the barrier is rejected. This block does not change unrelated overflow, frozen-history or coverage owners; their residual same-instant checks need a separate §3.5 sweep before all earlier edge records can be used as complete hot history or overflow evidence.

## Five methods

- **Decision table:** Direct authenticated manual edge yields state and event; approved physical manual origin yields the pair without a UserActor; unknown and external automation yield state only; absent exact event declaration rejects owner construction; missing authenticated actor blocks the owner and requires abort.
- **Boundary value analysis:** An edge half a second after the prior floor and half a second before the barrier survives queue and SQLite; a barrier-time initial assertion can follow in the same cycle; an inflight next cycle with only an interior fact seals, while a first or second fact after the barrier rejects. The coordinator's prior-floor rejection remains covered by its existing tests.
- **MC/DC:** Origin and actor proof branches are independent: manual direct requires UserActor, approved physical manual accepts none, nonmanual cannot carry one. Queue and batch reject only a regression of `when`, while allowing equal and increasing instants; existing strict order checks remain active.
- **Property-based testing:** Seeded Hypothesis examples exercise all three origin classes and assert that an event exists exactly for the verified manual class and that the state join field follows that class.
- **Mutation testing:** Isolated script `tests/v3/mutation_actuator_observation_cycle_owner.py` killed five selected mutants: omitted manual event, omitted state-buffer append, restored single-instant queue guard, restored single-instant batch guard, and an inverted inflight barrier check.

## Verification

- Regression path: first focused run failed on `FactRetryQueue`, then `BoundedPendingFacts`, then `compose_loss_free_cycle` when the earlier edge was forwarded and sealed.
- Focused owner, queue, pending-facts, SQLite batch, loss-free and inflight owner tests: 225 passed, seed 3145.
- Ruff lint and mypy (246 V3 sources) passed; five selected mutants killed.
- Full shared suite: 4,513 passed with seed 3145; diff check passed.

No planning edit, push or merge.
