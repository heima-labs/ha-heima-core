# C1 Fusion deadline cycle lease — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §5.2 and Layer 0 cycle/previous-view
ordering. `run_fusion_deadline_cycle` executes a delivered elapsed deadline
on the serialized loop. It opens a `Layer01CycleRunner` lease, captures the
empty fresh-intake barrier for a deadline-only cycle, runs the checked Fusion
root and descendants against live in-memory facts, then seals the exact
declared final state keys. Any raised error aborts the lease without sealing
the previous-cycle view. `Layer01CycleRunner.final_state_facts` reads these
keys from its own state coordinator, avoiding a second state-owner argument.

Five-method evidence:

- **Decision table:** a due callback commits root and descendant; invalid
  elapsed time raises and aborts; an old callback is inert in the Fusion owner.
- **Boundaries:** the callback fires exactly at the five-second dwell due
  instant and closes the lease with the two final facts.
- **MC/DC:** success requires a valid runner lease, captured barrier, valid
  deadline token and successful final seal; a failed Fusion step selects abort.
- **Property based:** the existing generated direct-chain test verifies
  values and ancestor-before-descendant forwarding independent of the lease.
- **Mutation:** selected mutants killed for omitting the barrier, final seal
  and abort.

The HA adapter still has to supply this function as its deadline delivery
port on the same loop, with a monotonic elapsed reading. The C1 generation
composer and numeric Formula unit policy remain open.

Focused Fusion/runner 16 and full V3 3,502 passed with seed 3145 and the
session-local Hypothesis no-deadline profile (two pytest rewrite warnings).
Ruff lint/format, mypy 160 sources and diff check passed.
