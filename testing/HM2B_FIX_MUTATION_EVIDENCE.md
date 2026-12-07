# HM-2b-fix mutation evidence

The unrestricted mutmut baseline failed twice before mutation testing on
`test_recovery_baseline_waits_for_space_without_new_queue_loss`: baseline seed
count `(5,)` instead of `(1,)`. The full V3 gate passed the same test. The
mutation run therefore selected `test_retention_steps.py` and the retention
tests in `test_active_cycle.py` with `-k 'retention or maintenance or watermark or count_due or closed'`.

Changed retention owner functions produced 206 checked mutants. After adding
settlement and exact-state assertions, 204 were killed. Two survivors change
`_arm_revision += 1` to `-= 1` or `+= 2`. Both preserve unique revisions and
the callback's equality comparison with the captured revision; the numeric
revision is not exposed or persisted. They are behaviorally equivalent.
