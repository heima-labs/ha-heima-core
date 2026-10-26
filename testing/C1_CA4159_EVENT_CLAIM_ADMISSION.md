# C1 CA4-159 event claim admission prerequisite

Planning authority: read-only `b74eb49b`, Layer 0 §4 and §10. The guard
checks an exact `(fact_type, where)` in the composed O(1) event index and
matches its owner before an append owner is invoked. A rejected key records
one in-memory producer diagnostic under `(producer_id, code)` with a fixed
64-character hashed reference, count and last canonical instant. It performs
no I/O and emits no `HouseFact`.

This is a guard prerequisite, not an integrated append port. The caller must
still bind the active generation and source/actor authority, event-family
deduplication, order allocation and synchronous buffer/queue delivery.

## Decision table

| Exact key | Owner | Result |
| --- | --- | --- |
| Declared | Matches | Admit; no diagnostic |
| Missing location or fact type | Any | Reject; diagnostic |
| Declared | Differs | Reject; diagnostic |

## Five techniques

- **Decision tables:** the three rows above, including another registered
  room, another event type and a wrong owner.
- **Boundary value analysis:** same fact type at the declared room and an
  adjacent room; valid and empty owner ids; first and repeated diagnostics.
- **MC/DC:** key presence and owner equality are varied independently while
  the other term of their `and` condition is true; both failure paths reject.
- **Property-based testing:** Hypothesis generates 30 distinct room ids and
  confirms none inherits the kitchen declaration.
- **Mutation testing:** temporary edits removing the exact-key check, owner
  equality, and repeat count were each detected (5, 1 and 1 test failures)
  and restored.

Focused tests passed 7/7 with seed 3145. The primary checkpoint records full
V3 and static gates.
