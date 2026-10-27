# C1 multi-instant overflow cycle owners — 2026-10-27

## Contract and change

Planning `c9a4dd8a`, Layer 0 §3.5 (`L0-CYCLE-INSTANT`), §4.6 (`L0-RETRY-QUEUE`) and §4.4 (`L0-OBSERVATION-COVERAGE`). `OverflowCycleOwner.seal` and `InFlightEvictionOwner.seal_old` required each retained fact's instant to equal `CycleInputBarrier.when`. A valid earlier ingress fact in the same cycle failed both owners. Regression tests demonstrated those failures before the code change.

Both owners now reject only a retained fact after the barrier. The caller's coordinator and queue remain responsible for the lower bound and ordered append instants; this block does not infer history completeness or grant coverage. The full append accounting check and durable batch marker remain in place. Discarded overflow facts are covered by their loss metadata, not by this retained-fact barrier check.

## Five-method evidence

| Method | Cases |
|---|---|
| Decision table | Earlier fact ≤ barrier → seal accepted; later fact > barrier → rejected; each owner exercises both rules. Equal facts remain covered by existing owner tests. |
| Boundary values | Exactly 1 µs before and 1 µs after the barrier, plus equality in existing tests. |
| MC/DC | Each owner changes one atomic barrier decision; no new compound Boolean decision is introduced. The surrounding blocked/sealed guard remains unchanged. |
| Property-based | Existing generated overflow and in-flight loss-bound tests ran under seed 3145; they verify preserved range accounting. The new barrier rule uses explicit boundary examples rather than a property that duplicates the comparison. |
| Mutation | `python tests/v3/mutation_multi_instant_cycle_owners.py`: green baseline, 2/2 equality-restoring mutants killed by the new regression tests. |

## Verification

- Focused owner suites: 72 passed.
- Full V3 suite: 4,567 passed (Hypothesis seed 3145).
- Ruff lint and format passed; mypy passed on 250 V3 sources; `git diff --check` passed.
- No live HA test. Retained-history selection and coverage still need the same barrier-aware review.
