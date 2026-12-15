# GC-1b2 mutation triage

- Scoped mutmut: `opening_security_passes` 15 killed; successor impact 62 killed, 3 equivalent survivors; bootstrap impact 40 killed, 3 equivalent survivors; `failed_action_guards` 19 killed, 1 equivalent survivor.
- The six impact survivors change only the validation error path, which is discarded when impact classification catches `StagingFailure`. The admission survivor reads a `None` alarm key only when no alarm is bound; that value is ignored by the evaluator.
- A targeted `test_alarm_add_breaks_null_guard_and_bootstrap` run in `mutants/` failed with `Stored Layer-5 Reaction cannot be restaged`; the same test passed outside `mutants/` (1 passed). Treat the in-mutants failure as a C-08 environment limitation for that run.
- C-09 (a) decision rows: `test_opening_security_availability_decision`, `test_bootstrap_opening_security_impact_decision`, `test_bootstrap_rejects_non_alarm_contract`, `test_successor_opening_security_occupancy_impact`, `test_successor_rejects_missing_or_changed_occupancy`, `test_successor_opening_security_alarm_impact`, and `test_successor_rejects_alarm_contract_change`.
