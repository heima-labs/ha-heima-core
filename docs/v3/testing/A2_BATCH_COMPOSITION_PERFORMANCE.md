# A2 backlog composition cost — 2026-10-20

`InFlightEvictionOwner` previously scanned all retained next-cycle facts once
per cycle marker while constructing a normal or extended exact follow-up SQL
batch. It also scanned the entire pending fact map when sealing each cycle
just to compare its facts' instant with the cycle instant. During a long
storage outage, those scans grew quadratically with backlog length. The
batch composer now groups retained facts by cycle in one pass and emits
markers in their original order, including cycles whose facts were discarded.
Cycle sealing compares its saved first fact instant with the completed cycle;
the existing `BoundedPendingFacts` admission guard rejects any second instant
within that cycle.

Five-method evidence:

- **Decision table:** retained versus discarded facts, normal versus extended
  exact follow-up, and old batch exact versus absent are covered by the
  existing SQLite owner matrix. A new 100-next-cycle SQLite case requires
  every exact fact and cycle marker to persist and all accounting to settle.
- **Boundary values:** one cycle and the existing 3/5-cycle cases remain
  covered; the new 100-cycle case exercises accumulated backlog. The wrong
  instant tests cover the first fact and a later fact of one cycle.
- **MC/DC:** the new grouping function has only independent single-condition
  branches (`prepared is None`, missing marker, duplicate marker). It adds no
  compound Boolean decision. The cycle-instant equality check is one
  condition; matching and mismatching cases exercise both outcomes.
- **Property-based:** the existing generated next-cycle length test varies
  one through five facts, including discarded facts, and verifies exact
  accounting and retained SQL membership. The 100-cycle regression checks
  the distinct long-backlog axis.
- **Mutation:** the updated selected runner kills omission of later batches,
  assignment of every retained fact to the first marker, and skipping the
  cycle-instant check. Its other 23 selected mutations remain killed.

The 100-cycle test observes zero scans of the retained-fact map during cycle
sealing. A local, in-process microbenchmark compared the previous nested
grouping expression with the new function on equal synthetic one-fact-per-cycle
inputs, 30 repetitions each. Results: 100 cycles 0.553 ms versus 0.027 ms;
500 cycles 14.768 ms versus 0.137 ms; 1,000 cycles 57.486 ms versus 0.270 ms.
This isolates Python grouping cost; it is not an end-to-end HA latency result
or a benchmark of SQLite writes. The grouping runs at storage dispatch, not
in fact evaluation. Per-cycle sealing no longer depends on backlog length.

A2 remains open: cycle markers are not yet charged to the shared 32 MiB queue
budget, repeated uncertain cohorts need bounded compaction, and in-flight
baseline seed composition is not implemented. No live HA or process-kill test
ran for this slice.

Verification: `.venv-v3/bin/python -m pytest -c pytest-v3.ini -q tests/v3
--hypothesis-seed=3145` passed 2,819 tests; the focused owner file passed 47.
The selected mutation runner killed 26 of 26 mutations. Mypy passed on 79
sources; Ruff lint and format passed on the three changed Python files;
`git diff --check` passed. The V3 specification validator still reports 9
layers and 0 open CA4 issues.
