# C1 CA4-159 exact event inventory and dependencies

Date: 2026-10-26. Planning `b74eb49b` was clean and read only. Layer 0
§4/§4.7/§13 owns the event producer inventory; Layer 2 staged Actuator
channels supply the two Layer-0 event declarations at each channel room.

`compose_fact_producers` now accepts immutable `EventProducerDeclaration`
records, validates their concrete fact type, exact registered Location,
claim owner and event persistence kind, rejects duplicate `(fact_type,
Location)` keys, and exposes an immutable O(1) `event_by_key` index. The
Layer-2 candidate recomposes its final producer snapshot with exact Actuator
declarations. Multiple channels or Actuators in one room yield one declaration
per event kind; an Actuator without channels yields none. The pure event
consumer impact classifier marks a missing or changed-owner exact event
producer `breaking` and aggregates multiple missing sources per consumer.

The Layer-3 exact resolver and event anchor/outcome stagers are documented
separately in `testing/C1_CA4159_LAYER3_EVENT_STAGING.md`. Complete
all-layer declaration ownership (Layer 4/5/6/7), live producer admission and
its §10 diagnostic, and persisted cross-layer dependency activation remain
open. `LossFreeCycleOwner.admit_prepared_event` currently assumes upstream
producer authorization; it is not an event claim guard.

## Five test-design techniques

| Technique | Evidence |
|---|---|
| Decision table | Matching event claim/owner/location stages; wrong owner/kind, missing location, duplicate key and malformed declaration reject. Actuator with channel declares both event kinds, without channels none. Candidate retains exact room claims; missing or changed-owner producer breaks an existing consumer. |
| Boundary values | Empty and one event inventories; two rooms; multiple Actuators in one room; an unregistered room; zero/one channel; one/two missing consumer sources. |
| MC/DC | Declaration matching independently tests owner, kind and location. Event impact tests missing key and changed owner separately while a same-key same-owner candidate stays unaffected. |
| Property based | Hypothesis permutes event declarations and Actuator order to preserve exact membership; distinct consumer IDs independently receive breaking impact. |
| Mutation | Isolated runner killed six selected mutations: duplicate-key guard, event-kind guard, Actuator channel presence, candidate event composition, missing-producer impact and changed-owner impact. No selected survivors. |

Regression first: the Actuator extractor and event-impact tests failed at
collection before implementation; the candidate integration assertion failed
with an empty event inventory before recomposition. Focused composition,
Actuator, candidate and impact tests passed. Full V3 suite and static checks
are recorded in WORKING_CONTEXT. No live HA test, planning edit, push or
merge.
