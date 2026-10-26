# C1 Layer-0 buffer requirement staging

Planning authority: read-only `b74eb49b`, Layer 0 §4.1. This pure staging
block composes a finite `BufferRequirement(stream, horizon)` union against
the exact state and event producer inventory. Every registered stream gets
the 15-minute default; each declaration can increase only its own stream's
horizon. The immutable plan feeds `StateTransitionBuffer`,
`EventOccurrenceBuffer`, and `HistoryViewRequirement` staging.

## Decision table

| Stream | Requirement | Result |
| --- | --- | --- |
| Registered state/event | None | 900 seconds |
| Registered state/event | Positive below 900 | 900 seconds |
| Registered state/event | One or more over 900 | Largest declared horizon |
| Undeclared exact state/event stream | Any | Reject |

## Five techniques

- **Decision tables:** rows above for state and event streams.
- **Boundary value analysis:** no declarations, 900-second floor, 1,800/
  3,600/7,200-second extensions, sibling room left at 900, wrong stream and
  invalid declaration shapes.
- **MC/DC:** exact producer presence changes admission while the requested
  horizon stays fixed; stream kind varies with exact registration preserved;
  a second larger/smaller request isolates the per-stream maximum.
- **Property-based testing:** Hypothesis generates two positive state-stream
  horizons up to 100,000 seconds and checks the effective horizon is their
  maximum with 900, while a sibling stays at 900.
- **Mutation testing:** temporary edits disabling state maximum, event
  maximum and default floor were all killed (2, 1 and 3 focused failures),
  then restored.

Focused tests passed 6/6 with seed 3145. The primary checkpoint records the
full V3 suite and static gates.
