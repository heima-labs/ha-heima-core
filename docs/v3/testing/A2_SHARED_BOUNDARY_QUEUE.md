# A2 shared cycle-boundary queue — 2026-10-20

Owning contract: planning Layer 0 §§4.2, 4.4 and 4.6 at `84f5263`,
including `L0-RETRY-QUEUE` dependencies. `FactRetryQueue` now admits a
prepared `CycleCommitMarker` at its post-fact position. Its canonical bytes
share the fact/loss budget, its lease follows the ordered prefix, and a
matched acknowledgement releases only the leased marker. Ordinary overflow
retains the boundary ahead of events; exceptional global overflow may evict
the oldest individual boundary and records its cycle-start loss instant.
Closure cannot pass an undurable marker from its prefix.

Five-method evidence:

- **Decision table:** ordinary room admits fact and boundary; event pressure
  evicts the event; exceptional pressure evicts the oldest boundary; an
  oversized marker yields a global-loss-only attempt; pending prefix marker
  rejects global closure.
- **Boundary values:** exact shared capacity one byte below, at and above
  the fact-plus-boundary charge; marker-only capacity at the reserved floor;
  a marker following the last fact ordinal; an old lease with a newer marker.
- **MC/DC:** the closure's independent pending-fact and pending-marker guards
  each have a focused test. Same-cycle order and instant validation are
  exercised independently by the queue tests; overflow branches are covered
  by exact-capacity and exceptional cases.
- **Property-based:** Hypothesis varies the later cycle id from 2 to 20 and
  checks oldest-boundary eviction, the loss instant, and in-flight detachment.
- **Mutation:** 20 selected queue mutants were killed, including six for
  boundary charge, acknowledgement, FIFO, append order, detachment and
  closure eligibility.

Full V3: 2,847 passed at seed 3145 with `pytest-v3.ini`; mypy passed on 80
source files; Ruff lint/format and diff check passed. No live HA or
process-kill test ran. The queue exposes marker leases, but the owner must
still compose each leased marker with its matching SQL transaction and exact
receipt before acknowledgement. A2 is therefore still open.
