# C1 exact Actuator channel-state claims

Planning source: read-only `b74eb49b`, Layer 0 §5.1.1.1 and §4/§4.7.
Every staged logical Actuator channel now contributes one exact state claim
`actuator.channel_state.<digest>` at its registered Location with owner
`layer0.channel_observation`. The digest is the full lowercase SHA-256 of
RFC-8785 canonical JSON for the ordered pair
`[actuator_id, controlled_channel]`. Registry candidate composition includes
these claims in the same pass as Sensor/Fusion state and Actuator event claims;
a duplicate digest rejects the candidate. This stages identity only. The
actual channel-state fact producer and HA observation adapter remain open.

## Decision table

| Staged Actuator channels | Result |
| --- | --- |
| No Actuator or no channel | No channel-state claim |
| One channel | One full-digest claim at its exact Location |
| Two distinct channels | Two distinct claims, stable order |
| Digest collision | Reject candidate |
| Unstaged input | Reject before composition |

## Five techniques

- **Decision table:** all rows above are exercised; the registry-candidate
  regression verifies the claim reaches the composed producer inventory.
- **Boundary values:** zero, one and two channels; 64-character full digest;
  distinct channel identity versus forced equal digest.
- **MC/DC:** this slice introduces no compound Boolean decision. Type and
  duplicate-digest guards are each toggled independently by the tests.
- **Property based:** seeded Hypothesis generates unique subsets of three
  channel names and verifies reversing channel order leaves the exact claim
  inventory unchanged, with one claim per channel.
- **Mutation testing:** temporary edits with guaranteed restoration reversed
  the digest input order (2 focused failures), bypassed the collision guard
  (1 failure), and omitted the registry composition call (1 regression
  failure). All three selected mutants were killed.

Regression first: the new registry assertion failed because the channel
claim was absent from `candidate.producers.state_claims`; it passed after
the implementation. Six helper/regression and 28 registry/impact focused
tests passed with seed 3145. Full V3/static gate results are recorded in
WORKING_CONTEXT. No live HA test, planning edit, push or merge.
