# HM-2a mutation evidence

`mutmut run` selected `HAActiveCycle._drain_writer*` against the new blocked-writer,
close, failed-batch delivery and unexpected-failure regressions. Triage:
8 killed, 1 timeout, 4 survived. All four survivors change only an exception
log message. The timeout removes the writer request reset and leaves the
coordinator looping.

The six-seed baseline failure came from the test counting every baseline
stream while a slow worker allowed a scheduled cycle to run between the
explicit cycles. That scheduled cycle seeded four Fusion streams in cycle 3;
the Sensor and channel were seeded in cycles 2 and 4. The test now checks the
Sensor and channel identities and their durable receipts, independent of
other valid seeds. It passes with a 20 ms delay in each batch write.

HM-2a-fix reran C-08 against the changed settlement and authority methods.
The focused baseline used the queued-cycle seed regression, slowed recovery
test and committed-revoke regression because the full instrumented baseline
stopped at `test_failed_active_batch_retries_all_cycles_in_one_write` before
mutation. Across those method selections, mutmut reported 128 killed and 113
survived; the remainder were unchecked. All six mutants on the new atomic
settlement lines (`_flush_pending_write` 72–77) were killed. The broad method
selection also included unchanged gap, closure and panel branches not exercised
by the focused baseline. Three authority survivors affecting fail-closed mode,
successful reload state and retry continuation were rerun with focused tests
and killed. The new generation-id helper had 6 killed and 11 surviving mutants
under the first-start fail-closed test; most survivors affect explicit successor
ids, which that first-start test does not exercise, or the id spelling shared
by both the write and fallback projection.

After the cancellation settlement change, `_flush_pending_write` was rerun
with the interrupted-wait regression: 39 killed, 41 survived across the whole
method. The mutation that omits `close_global` from the later awaited closure
survived the selected seed tests; they do not construct a closure at settlement.
The mutation that changes the method's final `True` to `False` also survived
because the selected tests inspect durable state, not the private return value.
