# A2 committed predecessor membership cost — 2026-10-20

The queue batch constructor must verify that each leased fact either belongs
to the exact committed predecessor by object identity or appears in the new
cycle batch. It previously scanned the predecessor tuple for every leased
fact. A successor containing N predecessor facts therefore did O(N²)
identity comparisons even before SQLite work. It now builds an identity set
once and looks up each leased fact in expected O(1), reducing this check to
O(N) time and O(N) temporary references. The set contains integer identities
only; it neither copies payloads nor changes the original-reference contract.

Five-method evidence:

- **Decision table:** a predecessor fact is accepted by identity; a new fact
  must occur at the next scheduled position; a missing new fact is rejected.
  The generated existing membership test and the new large-backlog test
  exercise these outcomes.
- **Boundary values:** the existing one-prior/one-new test covers the minimum
  useful predecessor. The new test leases 1,024 prior facts plus one new fact,
  then rejects a successor batch omitting that new fact.
- **MC/DC:** the existing `committed`/`scheduled` alternatives are unchanged.
  Their independent outcomes are covered by the accepted and omitted-new
  cases; no new compound branch was added.
- **Property-based:** the existing Hypothesis test varies the predecessor's
  cycle id over 1–27 and checks both accepted and rejected membership.
- **Mutation:** the selected compositor runner kills the equal-copy mutant,
  omitted-later-write mutant and all 18 selected semantic mutations. This
  guards the identity contract while the lookup representation changes.

Verification: the focused 1,024-prior regression and all 2,826 V3 tests
passed at Hypothesis seed 3145. Mypy passed on 79 source files; Ruff lint and
touched-file format and `git diff --check` passed. The selected compositor
runner killed 18 of 18 mutants. Complexity follows from the algorithm; no
live Home Assistant latency measurement is claimed.
