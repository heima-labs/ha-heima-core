# GC-1a mutation and validation limits

- C-08 selected 222 mutants: `validate_quiet_hours_binding`, `quiet_hours_key`,
  `quiet_hours_passes`, `failed_action_guards`, and `_guard_bindings`.
- The selected mutmut run completed. Triage at base `f66f7082` showed 146 killed
  and 76 survivors: 19 validator message-only, 32 staging unchanged-line,
  one staging `cast` runtime no-op, and 24 validator behavior/error mutants.
- The refreshed exact-error test copy killed all 24 validator behavior/error
  survivors in direct `MUTANT_UNDER_TEST` runs. The first manual replay used a
  resolved interpreter path and never loaded pytest; its results were discarded.
- Automatic approval review rejected deletion of `mutants/mutmut-stats.json`,
  including the escalated retry. Mutmut's original survivor counts retain
  cached-test status; direct replay is the evidence for the 24 changed-line
  behavior/error mutants.
- C-09 rows: `test_quiet_hours_only_available_exact_false_passes`,
  `test_quiet_choice_conditions_each_control_inclusion`, and
  `test_quiet_output_contract_decision` vary each compound condition.
- `npm run e2e` could not bind `127.0.0.1` in the sandbox. Automatic approval
  review rejected the escalated retry. Node unit tests and the build passed.
