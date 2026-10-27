# C1 multi-instant overflow index and global invalidation — 2026-10-27

## Contract and regression

Planning `c9a4dd8a`, Layer 0 §3.5 (`L0-CYCLE-INSTANT`) and §4.6 (`L0-RETRY-QUEUE`). A cycle has one barrier instant, but accepted facts may carry ordered instants within `(previous_cycle_instant, cycle_instant]`. The overflow snapshot validator, in-memory global invalidation marker and SQLite epoch update still required equal instants at different append positions of one cycle. New regression tests failed before the fix with their respective "one cycle ... one instant" errors.

The fix accepts nondecreasing instants at increasing append positions within one cycle, rejects a regression, and continues to require a strictly later instant for a later cycle. A replay of the exact same invalidation position still requires exactly the same instant. It changes no queue priority, loss extent, or durability rule.

## Five-method evidence

| Method | Cases |
|---|---|
| Decision table | Same-cycle later append with equal instant → valid; with greater instant → valid; with earlier instant → reject. Later cycle with equal/earlier instant → reject; later instant → valid. Identical invalidation position with different instant → reject. |
| Boundary values | Equality, +1 µs and -1 µs around a marker's instant; empty/pair overflow snapshots; same versus next cycle. The +1 µs case belongs to Layer 0 §3.5. |
| MC/DC | Position ordering and instant ordering are varied independently in the queue-loss and SQLite table tests. The compound SQLite same-cycle-and-regression condition has a same-cycle regression rejection, same-cycle increase acceptance and later-cycle increase acceptance. |
| Property-based | Existing Hypothesis overflow/queue-loss/SQLite invariants ran under seed 3145 in focused and full suites. The changed same-cycle boundary is exercised explicitly; no new property reimplements the ordering algorithm. |
| Mutation | `python tests/v3/mutation_multi_instant_overflow.py`: green baseline; 3/3 equality-restoring mutants killed by actual pytest failures in pure overflow, in-memory invalidation and SQLite epoch update. |

## Verification and next scope

- Focused three-module suite: 127 passed.
- Full V3 suite: 4,565 passed with seed 3145.
- Ruff lint/format, mypy on 250 sources and `git diff --check` passed.
- No live HA test. `OverflowCycleOwner`, `InFlightEvictionOwner`, retained-history selection and coverage still contain exact-equality checks and require a separate barrier-aware review.
