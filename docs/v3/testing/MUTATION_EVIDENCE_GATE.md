# Targeted mutation evidence gate — 2026-10-19

> Superseded 2026-10-28 by C-05 (mutmut only); kept as history. See `IMPLEMENTATION_DECISIONS.md` R-15.

Ten targeted mutation scripts previously counted every nonzero pytest status as
a kill, including collection errors and missing tests. They now run an unmutated
baseline and use `tests/v3/mutation_result.py` to require pytest exit 1, a
`FAILED` test node, a nonzero failed-test summary and no error summary.

| Exit | Failed node | Failed summary | Error summary | Outcome |
| --- | --- | --- | --- | --- |
| 1 | yes | yes | no | behavioral kill |
| 0, 2 or 5 | any | any | any | reject |
| 1 | no | yes | no | reject |
| 1 | yes | no | no | reject |
| 1 | yes | yes | yes | reject |

- **Decision table:** the eight table cases in `test_mutation_result.py` cover
  successful, survived, collection-error, absent-test and mixed-result paths.
- **Boundary values:** pytest statuses 0/1/2/5, zero versus one failed test,
  and zero versus one error are the meaningful classifier boundaries.
- **MC/DC:** the accepted case and each rejected row vary one of the four
  conditions independently: exit code, failed node, failed summary and error
  summary.
- **Property:** Hypothesis varies the passing count and error count from 0 to
  100: additional passing tests preserve the kill; any positive error count
  changes it to reject. Seed 3145 in the full V3 suite.
- **Mutation:** four isolated source mutants separately disable each gate;
  all four yielded a failed assertion in `test_mutation_result.py`. All 34
  targeted application mutants across the ten migrated scripts yielded pytest
  test failures with unmutated baselines green. These results do not establish
  an end-to-end HA cycle or validate unreviewed mutation scripts.

The classifier is deliberately limited to the targeted scripts migrated here.
It does not classify every mutmut result or prove that a failing assertion
matches the intended contract; each targeted mutant still needs semantic review.
