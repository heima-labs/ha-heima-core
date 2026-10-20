# A2 iterative predecessor proof — 2026-10-20

Owning contract: planning Layer 0 §§4.2, 4.4 and 4.6 at `84f5263`, through
registry `L0-RETRY-QUEUE` and its state-history/observation-coverage closure.
An uncertain follow-up may require proof of an exact committed predecessor
before another transaction can acknowledge retained facts. The previous
`QueueAttemptBatchWrite` validation and receipt probe recursively traversed
that predecessor chain. A long run of lost receipts raised `RecursionError`
before it could classify durable rows. The new traversal validates and probes
oldest to newest in one explicit loop, and rejects reference cycles.

Five-method evidence:

- **Decision table:** no predecessor validates/probes one batch; an exact
  predecessor permits the later batch; an absent predecessor rejects it; a
  reference cycle is rejected before SQL. Existing single/two-batch tests and
  the new generated/long-chain/cycle cases cover these outcomes.
- **Boundary values:** one existing ordinary batch, two generated batches,
  2–12 generated batches, and 90 batches with a deliberately constrained
  Python recursion limit. Each generated cycle has a later real instant.
- **MC/DC:** the new chain traversal and exact-proof checks each have one
  atomic condition; no new compound Boolean decision was introduced.
  Existing local membership/seed decisions were moved unchanged.
- **Property-based:** Hypothesis generates chain lengths 2–12. Every exact
  chain probes exact; removing the oldest durable fact and marker makes the
  same later chain fail closed.
- **Mutation:** the selected compositor runner kills 19/19 mutants, including
  a new mutant that skips an intermediate predecessor's exact SQL proof.

The 90-cycle test was run against the previous committed implementation in an
isolated temporary copy: it failed with `RecursionError`. It passes after the
change. Focused compositor tests: 30 passed. Full V3: 2,830 passed at seed
3145 using `pytest-v3.ini`. Mypy passed on 79 source files. Ruff lint and
format, and `git diff --check` passed. No live HA or process-kill test ran.

This removes a call-stack failure, not the memory/time growth of repeatedly
unresolved proof chains. The shared 32 MiB queue still does not admit or
charge real continuity markers. Those remain A2 requirements.
