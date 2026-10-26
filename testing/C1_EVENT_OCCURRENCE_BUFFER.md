# C1 Layer-0 event occurrence buffer

Planning authority: read-only `b74eb49b`, Layer 0 §4.1. This in-memory
buffer accepts already authorized, ordered `PreparedPendingFact` events for
exact registered event streams. It preserves repeated equal-time occurrences,
applies a per-stream `max(15 minutes, declared horizon)` policy, and removes
expired events only during explicit off-path maintenance. It neither grants
source/generation authority nor certifies observation coverage.

## Decision table

| Input | Result |
| --- | --- |
| Registered event with strictly increasing order and valid cycle time | Append once |
| Repeated payload in same concurrent group with a later ordinal | Append again |
| Missing stream, state candidate, duplicate/regressing order, inconsistent cycle time | Reject without mutation |
| Event at `now - horizon` during maintenance | Evict (open left boundary) |
| Event after `now - horizon` | Retain |

## Five techniques

- **Decision tables:** rows above, plus independent streams and horizons.
- **Boundary value analysis:** declared horizons below/at/above 900 seconds;
  maintenance at one microsecond before, exactly at and one microsecond after
  expiry; invalid order and maintenance-clock regression.
- **MC/DC:** order equality versus increase with time held fixed; same-cycle
  versus later-cycle time constraint; expiry equality versus just earlier.
- **Property-based testing:** Hypothesis generates up to 30 distinct event
  instants and checks retained records equal the strict open-window set after
  maintenance, with no change on a repeated maintenance call.
- **Mutation testing:** three temporary edits disabled the open-start eviction
  boundary, the default 15-minute floor and strict append-order equality.
  Focused tests killed all three (3, 2 and 1 failures); sources were restored.

The regression test initially failed at collection before the module existed.
Focused tests passed 21/21 with seed 3145. Full V3/static gates are recorded
in the implementation checkpoint.
