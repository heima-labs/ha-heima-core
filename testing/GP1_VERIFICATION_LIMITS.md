# GP-1 verification limits

- Scoped mutmut was started for `reaction_descriptors.py` and `goal_device_needs.py`.
  Generation produced 222 and 572 module mutants respectively. The changed
  functions account for 571 mutants, above the C-08 limit of about 300, so the
  run was stopped before test execution. `v3_compound_decisions.py --base
  e20d1b45` reports zero compound decisions on changed lines after the
  decision paths were split. CA4-259/S15, S16, S17 and S20 have scenario tests.
- Panel E2E could not start its local server in the sandbox (`listen EPERM:
  operation not permitted 127.0.0.1`). The escalated `npm run e2e` request
  returned `approval request failed`, so no E2E result is claimed.
