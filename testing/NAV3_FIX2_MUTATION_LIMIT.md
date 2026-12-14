# NAV-3-FIX2 mutation limit

`stage_without_failing_edits` generated 65 selected mutants. The mutmut run
stopped before any mutant ran: its baseline failed in
`test_recovery_baseline_waits_for_space_without_new_queue_loss` (`(5,)` versus
`(1,)`; 81 passed, 1 failed). The resumed mutation results are in
`testing/FIX_MUTMUT_BASELINE_MUTATION.md`.

C-09(a) decision rows: `test_failure_identity_requires_all_three_fields`
varies each identity field independently; `test_failure_edit_match_requires_dictionary_and_identity`
varies dictionary type and identity match; `test_dependent_failure_suppression_needs_code_and_removed_kind`
varies error code and dependency kind independently. All are parametrized in
`tests/v3/adapters/ha/test_failing_edit_recovery.py`.
