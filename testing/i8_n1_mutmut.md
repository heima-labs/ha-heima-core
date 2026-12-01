# I8 N1 mutation check limitation

The first mutmut stats collection stopped at the unrelated
`test_restart_reconciles_available_orphan_once` under instrumentation; the
ordinary full pytest gate passed. A focused stats selection over the changed
outbox, append-once, pair-admission and delivery functions completed.

The selected run reported 569 generated: 120 killed, 96 survived, 17 no tests,
336 not checked. Triage classified 54 survivors as message-only. Six other
survivors were on the unchanged actuator append-once branch. Three were on
outbox read fields removed afterward as unused. The remaining survivor
groups were inspected: invalid keys, outbox terminal transitions, pair
admission order and cycle identity, and before/after-commit delivery. Focused
regressions were added for these decisions after the selected run; the count
above is the recorded pre-regression result, not a final mutation score.

No numerical mutation threshold is approved by `DEVELOPMENT_POLICY.md`.
