# Completed-cycle append accounting — 2026-10-16

Planning Layer 0 §§4.2, 4.4 and 4.6 distinguish the intake append position
from the full completed-cycle position. Later DAG facts can share the cycle
instant. A global closure using only the intake ordinal could therefore omit
accepted facts. `CycleAppendAccounting` registers one obligation in the existing
`AccountingInventory` for each coordinator append order and accepts registrations
only in contiguous order. At seal it compares the registered count with the
coordinator's `CompletedCycleBoundary.max_append_ordinal` and captures the full
inventory sequence, including independently registered audit/continuity/loss
obligations. It retains only ordinal integers until seal, not payloads or a
second queue. The snapshot's `is_accounted` delegates to the existing complete
prefix gate; it never marks pending SQL work durable.

The owner must call `register_append` synchronously at every accepted append
and must register all independent obligations in the same inventory before
sealing. The snapshot cannot discover an omitted producer, prove that HA intake
was fresh/complete, or certify that no new loss occurred during closure. It is
an internal prerequisite, not a global closure authorization.

## Five-method evidence

- Decision table: valid state fact or append-positioned audit registers once;
  foreign cycle, duplicate ordinal, skipped ordinal and nonappend kind reject
  without allocating another obligation. Seal accepts empty/full cycles and
  rejects missing positions before or after intake, foreign cycle and a final
  boundary preceding intake. Post-seal registration/seal reject.
- Boundary values: ordinal 1, the next ordinal, a skipped ordinal, zero-append
  cycle, one pre-intake append and one later DAG append; the latter is required
  even though intake captured only the first. Process-local sequence 0 and an
  independent pending obligation are exercised.
- MC/DC: no new compound Boolean decision is introduced. The existing
  `continuity_barrier_accounted` gate independently varies complete inventory,
  pending obligations and a producer blocker in the real matched-writer test.
- Property based: 30 Hypothesis examples (seed 3145) generate 0–30 append
  positions on either side of intake and check that the sealed full maximum and
  accounting sequence equal the complete accepted total.
- Mutation: pinned mutmut 3.8.0 in an isolated copy, only the new module,
  selected focused tests, seed 3145, four children. Final source campaign:
  146 generated, 93 killed, 49 reviewed equivalent survivors and 4 no-test
  constructor mutations reviewed equivalent. 52 of the 53 equivalent
  mutations alter only exception prose; one changes initial `False` to `None`
  for a private flag used only by truthiness and set to `True` on sealing.
  No timeout/error. Initial source stored unused item refs by ordinal; mutation
  exposed that only ordinals matter, so it was reduced to an ordinal set before
  the final campaign.

The matched-writer test uses real SQLite and exact inventory settlement for a
fact, independent audit, loss declaration and the declaration item. Full suite,
lint, format and type results are recorded in `WORKING_CONTEXT.md`. No live HA
intake, closure transaction or hardware test was run.
