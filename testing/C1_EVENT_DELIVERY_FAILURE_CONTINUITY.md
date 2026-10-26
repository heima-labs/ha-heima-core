# C1 event forwarding failure and history continuity

Planning source: read-only `b74eb49b`, Layer 0 §4/§4.1/§4.4 and §10.
The concrete loss-free event binding now requires an `InProcessContinuity`
owner. Once an exact claim is admitted, any failure in buffer preparation or
queue forwarding blocks the cycle event port and invalidates continuity for
that exact event stream. If the stream is absent from the continuity
inventory, process-wide metadata trust is invalidated. An undeclared exact
claim remains a diagnosed rejection before order, buffering or failure
reporting. The failed event may already be present in the in-memory buffer;
its window remains incomplete because the trust verdict is false.

## Decision table

| Claim | Forward | Continuity stream | Result |
| --- | --- | --- | --- |
| Exact | succeeds | registered | event reaches queue; trust unchanged |
| Exact | fails | registered | port blocked; exact stream trust false |
| Exact | fails | absent | port blocked; process trust false |
| Undeclared | not attempted | any | diagnostic only; trust unchanged |

## Five techniques

- **Decision table:** the four rows above are tested through the concrete
  loss-free owner, event buffer, claim ledger and queue.
- **Boundary values:** zero versus one accepted order, before versus after a
  buffer append, registered versus absent continuity stream, first failure
  versus rejected retry on a blocked port.
- **MC/DC:** an exact claim and open owner reach forwarding; changing only
  the claim to an undeclared Location avoids forwarding/failure reporting.
  With the same valid claim and failed delivery, registered versus absent
  continuity stream independently selects stream or process invalidation.
- **Property based:** the existing seeded occurrence property exercises 1–6
  successful deliveries; failure cases test the relevant closed finite
  outcome classes without treating event payload equality as identity.
- **Mutation testing:** temporary edits with guaranteed restoration skipped
  the forwarding-failure callback (1 focused failure) and skipped the
  process-wide fallback for an unregistered stream (1 focused failure).
  Both selected mutants were killed.

The continuity owner still needs truthful validated fresh intake, exhaustive
gap reporters, and matched durable settlement before a complete history view
can be published in a live integration.
Seven focused storage tests and the shared 4,374-test V3 suite passed with
seed 3145. The original event ingress's seven focused tests also pass.
