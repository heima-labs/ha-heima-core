# C1 Fusion cycle owner — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §5.2 and Layer 0 cycle ordering. The
`FusionCycleOwner` runs a staged DAG only after the intake barrier, with the
paired cycle clock and active producer generation. It reads current Sensor
and Fusion facts, executes a rule, applies its elapsed deadline decision,
admits a changed analyzer fact through the shared state coordinator, and
forwards that transition inline before visiting descendants. A delivered
deadline is checked against rule, generation and token, then reevaluates
the root and only its staged descendants from fresh inputs. The callback
port reports the deadline to the outer cycle owner, which must open the
next cycle lease. No numeric Formula unit policy is decided here.

Five-method evidence:

- **Decision table:** full DAG, targeted callback, stale generation/token,
  missing input/output port, absent barrier and mismatched clock.
- **Boundaries:** dwell just due at 5 seconds commits a live candidate;
  a Sensor becoming unavailable before that callback withdraws the old
  candidate and propagates unavailable facts without arming another timer.
- **MC/DC:** barrier and clock independently gate evaluation; callback
  generation and token independently gate targeted recomputation; exact
  output and required input port coverage independently gate construction.
- **Property based:** generated booleans preserve value and ancestor-before-
  descendant order across a two-rule direct chain.
- **Mutation:** selected mutants killed for evaluating all rules on a
  callback, omitting inline forwarding, and ignoring the intake barrier.

The owner is serial and ephemeral. The surrounding `Layer01CycleRunner`
still owns lease creation, previous-cycle sealing, and forwarding failure
handling; integrating its deadline callback and staging the full C1
generation remain open. An exception during forwarding aborts this call;
the caller must fail the cycle rather than complete it.

Focused 7 and full V3 3,500 passed with seed 3145 and the session-local
Hypothesis no-deadline profile (two pytest rewrite warnings). Ruff
lint/format, mypy 159 sources and diff check passed.
