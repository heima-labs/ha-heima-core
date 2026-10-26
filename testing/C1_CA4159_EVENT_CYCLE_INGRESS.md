# C1 CA4-159 event cycle ingress

Planning authority: read-only `b74eb49b`, Layer 0 §4 and §10. The cycle
ingress binds one already staged event-claim inventory to the coordinator's
captured generation. It checks the active cycle before any claim lookup,
rejects undeclared exact keys with the producer diagnostic, then allocates
the shared `AppendOrder`, prepares the event once, appends it to the exact
short-term buffer and hands it to an ordered delivery owner. A forwarding
failure blocks the port. The caller must still use a trusted producer
adapter for source/actor authority and event-family deduplication, and must
record a continuity gap if a post-buffer delivery fails.

## Decision table

| Cycle/claim/buffer | Result |
| --- | --- |
| Active, exact owner/key, registered stream | One order, buffer append and delivery |
| Active, undeclared key | Diagnostic; no order, buffer append or delivery |
| Stale cycle/generation | Reject before claim diagnostic or order |
| Active claim, missing buffer stream | Block before order |
| Delivery raises | Keep buffer record, block further admissions; caller handles gap |

## Five techniques

- **Decision tables:** rows above, with repeated equal-time events preserved.
- **Boundary value analysis:** first and second ordinal; valid/invalid room;
  cycle instant and one microsecond later; present/missing buffer stream.
- **MC/DC:** exact claim presence changes with cycle held active; active
  generation changes with the same undeclared fact; buffer stream presence
  changes with the same valid claim; delivery success/failure varies after
  the same accepted buffer append.
- **Property-based testing:** Hypothesis generates 1–20 repeated occurrences
  and verifies one sequential ordinal and buffer/delivery item per emission.
- **Mutation testing:** temporary edits skipping the active-cycle fence,
  exact-claim guard or delivery call were all detected (1, 1 and 4 focused
  failures) and restored.

Focused ingress/claim/coordinator tests passed 56/56 with seed 3145. Full
V3/static gates are recorded in the implementation checkpoint.
