# C1 Layer-3 causal aggregate feature staging

Planning authority: read-only `b74eb49b`, Layer 3 §4.2 and §9. This block
stages declarations only. Historical window reconstruction, coverage, family
validation, and complete `SampleBinding` admission remain separate.

## Decision table and boundaries

| Source | Aggregation | Result |
| --- | --- | --- |
| Exact event | `event_count` | Admit; event occurrence value contract unused |
| Exact boolean state | `true_duration` | Admit |
| Exact numeric state | `mean`, `minimum`, `maximum` | Admit |
| Event with state aggregation, or state with `event_count` | Any | Reject |
| Categorical state with numeric aggregation | Any | Reject |
| Type claim without exact event/state location | Any | Reject |

The tests also cover empty and duplicate names, required and optional missing
representation rules, unregistered representation ids, absent staged state
value contracts, unsupported aggregate names, `Window(0.001)` and a forged
zero-second `Window`. A directly constructed staged result is rejected.

## Five techniques

- **Decision tables:** source and aggregate matrix above.
- **Boundary value analysis:** empty feature tuple, duplicate name, positive
  fractional window, forged zero window, exact versus undeclared location.
- **MC/DC:** state/event pairing is varied while the aggregate stays fixed;
  numeric/boolean contract kind is varied while exact state source stays
  fixed; requiredness and representation presence are varied independently.
- **Property-based testing:** Hypothesis generates unique feature-name lists
  and checks staged order and cardinality without mirroring validation code.
- **Mutation testing:** two temporary source edits, each restored after its
  focused run, disabled the value-kind guard and the event-kind guard. Both
  were killed (3 and 1 focused test failures).

The regression test initially failed at collection because the aggregate
staging module did not exist. Focused aggregate and sequence tests passed
36/36 with seed 3145. Ruff lint passed; the primary integration checkpoint
records full suite, formatting, mypy and diff results.
