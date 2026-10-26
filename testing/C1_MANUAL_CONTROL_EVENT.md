# C1 Layer-0 manual-control event materialization

Planning authority: read-only `b74eb49b`, Layer 0 §5.1.1 and §4.2, Layer 1
§4.2. `ManualControlEventProducer` is cycle-bound to the exact event ingress.
Its caller must first prove a changed registered channel, a direct authenticated
user command or core-approved physical control, and a fresh non-forgeable edge
identity. Construction of `VerifiedManualControlEdge` does not prove any of
those external observations. The producer checks staged channel membership,
creates only the three approved value fields, assigns `user_response` source
shape without accepting a caller-supplied `FactSource`, then deduplicates only
this event family by `control_edge_id` before exact claim/order/buffer delivery.

## Decision table

| Staged channel | Actor shape | Edge id | Result |
| --- | --- | --- | --- |
| Registered | user plus `UserActor` | fresh | one redacted event |
| Registered | physical without `UserActor` | fresh | one redacted event |
| Registered | valid | identical retry | no second event/order |
| Cycle ended | valid | identical retry | reject stale producer |
| Registered | valid | same id, different fact | producer-contract error |
| Absent Actuator or channel | valid | fresh | reject before append |
| Registered | user without actor, physical with actor, or other actor | fresh | reject edge construction |

## Five techniques

- **Decision table:** each row above maps to a focused pytest case; independent
  distinct physical edges retain two occurrences.
- **Boundary values:** empty identifier rejected by the edge constructor;
  first versus repeated identical edge id; one versus two distinct physical
  edge ids; registered versus immediately absent channel; active versus ended
  cycle for the same duplicate retry.
- **MC/DC:** for registered channel admission, one test changes Actuator
  presence and another channel presence while other inputs stay valid. For
  actor shape, user/physical and matching/missing actor vary independently.
  For deduplication, equal id with equal/different fact changes the outcome
  while the staged channel and actor remain fixed.
- **Property based:** seeded Hypothesis generates 1–15 attempts over six edge
  identities and asserts one append per distinct identity, independent of
  repetition order; it does not equate arbitrary equal-payload events.
- **Mutation testing:** a temporary file edit with guaranteed restoration
  changed channel membership `or` to `and` (2 tests failed), duplicate retry
  suppression to a success return (1 failed), and assigned `system` rather
  than `user_response` source kind (1 failed), and skipped the duplicate
  retry's active-cycle fence (1 failed). All four selected mutants were
  killed by the focused test file; no surviving selected mutant.

The trusted HA direct-command/physical adapter, normalized observation edge,
source identity minting and queue continuity owner remain integration work.
Eleven focused tests passed with Hypothesis seed 3145. Full V3/static gate
results are recorded in WORKING_CONTEXT.
