# A2 repeated absent follow-up compaction — 2026-10-20

The in-flight owner previously retained every fact record that a failed
follow-up had attempted, even after a serialized SQLite probe proved that
attempt completely absent. Later overflow could discard those facts but the
owner still kept their explicit payload and accounting objects across each
failed retry. The owner now forgets only discarded next-cycle records after
the exact absence probe and after checking the current queue lease's durable
loss coverage. It keeps the accepted append count, merged per-stream loss
bounds and `forgotten_through` sequence. The next trusted SQL callback must
commit the loss marker before those implicit obligations can settle as
`loss_declared`. An exact probe keeps the original batch/reference path.

The new real SQLite regression forces two follow-ups to fail before COMMIT.
Each failure occurs while a newer cycle evicts the attempted state fact. Before
the fix, the owner retained two and then three next-cycle fact records after
the absence probes; now it retains one in each step. A final transaction
persists all four cycle markers, the first and last retained facts, the loss
declaration, and settles every inventory obligation. The regression failed on
the old retained-record counts before implementation.

Five-method evidence:

- **Decision table:** active/uncertain versus proved absent; discarded versus
  retained record; absent versus exact durable batch; covered versus missing
  queue loss. The new test covers two absent/discarded passes and a retained
  successor; existing exact/absent and loss-coverage tests cover the other
  outcomes. Active worker membership is never forgotten.
- **Boundary values:** zero additional retry is covered by ordinary success;
  one uncertain follow-up by the existing receipt tests; two consecutive
  absent follow-ups by the new regression. The final retained fact sits at
  the one-fact queue capacity boundary while earlier transitions are lost.
- **MC/DC:** the new `proved_absent`, `record.discarded`, and `late` decisions
  are each single-condition branches. No compound Boolean decision was added.
  The existing admission condition that keeps active/attempted records is
  unchanged and exercised by the held-worker regressions.
- **Property-based:** generated lists of 1–20 discarded instants in arbitrary
  order require the compact per-stream bounds to equal their minimum and
  maximum. This is the coverage summary carried after explicit records are
  released.
- **Mutation:** omitting compaction after a proved-absent probe is killed by
  the new SQLite regression. The updated old mutation that keeps discarded
  records is still killed by the long-outage regression. The selected runner
  killed all 28 owner mutations from a green baseline.

The extra scan happens only after an uncertain storage attempt has been
probed absent, off the fact-admission and evaluation paths. It releases
payload references rather than copying them. This narrows memory growth for
repeated absent attempts, but A2 still lacks a shared 32 MiB charge for cycle
markers, compact settled predecessor proof over indefinitely chained exact
follow-ups, and in-flight baseline seed composition. No live HA or process
kill test ran.

Verification: 50 focused owner tests and 2,822 full V3 tests passed at
Hypothesis seed 3145. Mypy passed on 79 source files; Ruff lint and touched
file format passed; `git diff --check` passed. The selected owner mutation
runner killed 28 of 28 mutations.
