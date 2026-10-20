# A2 in-flight baseline seed composition — 2026-10-20

Layer 0 §4.6 requires a fresh retained state assertion and its validity seed
to commit atomically after global queue invalidation. The in-flight owner now
registers a caller-validated seed against its original retained current-cycle
fact, carries eligible seeds into the normal and extended follow-up batches,
and removes them when queue admission discards the fact or advances the global
invalidation. Matched settlement releases the attempted seed references.

A real SQLite regression opens the global gap in a later cycle while the
first cycle is already durable. A fresh state fact remains queued with its
seed. The first follow-up fails before COMMIT, and neither fact validity nor
the seed is durable. A serialized probe must classify that batch as absent:
the expected global epoch also does not exist yet. The retry writes the
invalidation, fact, marker and seed atomically. A direct SQLite test isolates
that absent opening and confirms the exact receipt afterward. The in-flight
test failed first because `register_seed` was missing; after owner support, it
exposed the probe's premature stale-epoch rejection.

Five-method evidence:

- **Decision table:** absent batch with absent global epoch and seed is
  retryable; exact batch with matching epoch and seed is acknowledged; exact
  batch with missing validity is rejected; exact batch with changed global
  epoch is rejected. Direct probe tests cover all four outcomes.
- **Boundary values:** one lost oversized fact opens the epoch; one retained
  fresh state fact and one seed fit the bounded queue. Existing zero-seed
  batch tests cover the empty-seed boundary.
- **MC/DC:** the absent classification requires all new cycle rows absent and
  no loss or seed row present. Existing partial/exact tests vary the cycle and
  metadata terms independently; the new opening test covers both absent.
  The stale-epoch decision is deferred until after complete absence and its
  exact-batch rejection is independently tested.
- **Property-based:** existing generated retained-baseline cases for the
  single-cycle owner exercise 1–8 seed counts and durable validity. The
  in-flight extension uses the same `BaselineSeedWrite` and queue compositor;
  no separate generated oracle duplicates those contracts.
- **Mutation:** omitting in-flight seeds, rejecting an absent seeded opening,
  ignoring a stale seed epoch, or accepting missing seed validity are each
  killed by behavioral tests. The selected owner and compositor runners kill
  all their mutations from green baselines.

The seed registration lookup is indexed by append order. The probe now reads
the latest global epoch once per seeded batch rather than once per seed.
Seed sorting occurs at dispatch, off the per-fact admission path. This is
mechanism for a caller-supplied fresh assertion; the producer freshness and
fair scheduling authority remains outside this owner. No live HA latency or
process-kill result is claimed.

Verification: 77 focused owner/compositor tests and 2,824 full V3 tests
passed with Hypothesis seed 3145. Mypy passed on 79 source files. Ruff lint
and touched-file format passed with `ruff-v3.toml`. The selected owner runner
killed 29 of 29 mutants; the compositor runner killed 18 of 18.

## Exact predecessor with a later seed

A separate real SQLite regression loses the receipt after the first seeded
follow-up COMMIT, while keeping its fact and validity row durable. It then
admits another cycle with a fresh state key and a second seed. The serialized
probe proves the original batch exact; the extended successor writes only
its later cycle and seed, preserving both distinct seed rows and all three
cycle markers. This exercises the exact/late row of the decision table and
the one-prior/one-later seed boundary. MC/DC varies the seed order across the
`attempted_end` boundary. The selected mutation that repeats the prior seed
in the extended batch is killed by this test. Generated seed counts remain
covered by the shared compositor/single-cycle tests above.

Verification for this follow-up slice: 1 focused regression and 2,825 full
V3 tests passed at seed 3145; mypy passed on 79 source files, Ruff lint and
touched-file format passed, and the owner runner killed 30 of 30 mutants.
