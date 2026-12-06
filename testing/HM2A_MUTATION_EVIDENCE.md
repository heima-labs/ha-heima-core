# HM-2a mutation evidence

`mutmut run` selected `HAActiveCycle._drain_writer*` against the new blocked-writer,
close, failed-batch delivery and unexpected-failure regressions. Triage:
8 killed, 1 timeout, 4 survived. All four survivors change only an exception
log message. The timeout removes the writer request reset and leaves the
coordinator looping.

The initial whole-suite mutmut statistics run stopped before mutation at
`test_global_recovery_seeds_sensor_and_channel_over_successive_cycles`:
the instrumented baseline observed six seeds where the test expected two.
That test passes alone and the full repository gate passes. A second run
limited to the two active-cycle test files hit the same baseline failure;
the selected regression tests allowed the coordinator method to be checked.
