# A2 matched predecessor compaction — 2026-10-20

When a follow-up transaction committed while a later cycle was being
admitted, the owner retained the already matched `QueueAttemptBatchWrite`,
its predecessor chain, old fact records and accounted cycle markers. The next
dispatch unnecessarily probed those settled rows and attached them as a
`committed_prior` to another batch. Repeated successful follow-ups could
therefore retain a growing SQL proof chain and repeat durable checks despite
each earlier lease already being acknowledged.

On a matched follow-up completion, the owner now advances its owned
accounting-sequence prefix by the attempted old and next-cycle obligations,
removes attempted fact/seed references and cycle/loss obligations, and leaves
only the later cohort pending. It keeps the later loss bounds and scalar
forgotten boundary. The next dispatch uses an ordinary queue batch; a failed
or uncertain receipt still uses the exact predecessor probe before settlement.

Five-method evidence:

- **Decision table:** matched success with no later cohort resets the owner;
  matched success with a later cohort compacts; failed or uncertain completion
  retains the exact original batch for probing. Existing receipt tests and
  the new repeated matched-success regression cover these rows.
- **Boundary values:** the existing one-later-cycle test now checks that the
  predecessor batch is released. A new real SQLite test holds and settles ten
  successive follow-ups, admitting one new cycle during each worker. After
  each settlement exactly one cycle and one fact remain pending; all twelve
  cycle markers are durable after the final write.
- **MC/DC:** the success and `later accepted count > attempted count`
  decisions vary independently across existing ordinary-success, failed and
  held-worker tests. The new regression checks every successful later-cohort
  branch, including the accounting-sequence update.
- **Property-based:** the existing generated multi-cycle and loss-bound tests
  vary append counts and loss instants, checking that compacted obligations
  preserve original membership and merged coverage bounds.
- **Mutation:** retaining `_next_write` after matched settlement and omitting
  the old accounting-prefix increment are killed by the repeated/held-worker
  tests. The selected owner runner killed all 30 current mutants. An obsolete
  mutant requiring acknowledged prior loss in the later exact path was
  removed: matched success now drops that predecessor before the next write.

Verification: 53 focused owner tests and 2,827 full V3 tests passed at seed
3145. Mypy passed on 79 source files; Ruff lint, touched-file format and
`git diff --check` passed. The owner runner killed 30 of 30 mutants. This
compacts matched success; repeated unresolved uncertain receipts remain a
separate bound to review. No live HA latency result is claimed.
