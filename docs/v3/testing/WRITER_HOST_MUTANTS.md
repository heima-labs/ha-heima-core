# Writer host mutation review — 2026-10-16

Pinned mutmut/Python3.14.5, isolated temporary copy. Temporary only_mutate:
`custom_components/heima/v3/storage/writer_host.py`, selected test_writer_host.py,
seed3145. `mutmut run --max-children 4`; restore permanent V3 scope plus the host.

Early campaigns strengthened actual worker ownership/capacity, non-joining shutdown,
read-only mutation admission and bounded test-event waits. A new-slice review then
reproduced executor startup leaving an orphan WorkItem; fixed before commit, with
its regression failing first. Final fresh source campaign: **317 mutants**. Added
bare-startup/read failure coverage after that source freeze and reran the affected
dispatch mutant. **Final status: 216 killed, 101 reviewed equivalent survivors**,
zero timeout/error/skipped/untested. No production source changed afterward.

## Equivalent survivors

- 84 alter only exception arguments, preserving exception class, branch, mutation,
  result and outcome (80 standalone raises, 4 nested closed-refusal errors). No
  consumer depends on generic error prose.
- 4 alter only the worker's human-readable name prefix, not count or ownership.
- 3 replace internal false flags by None; each is used by truthiness and reset before
  subsequent use: initial failed, reset failed, entered-transaction phase flag.
- 1 changes the ignored validation-only DurableWriteOutcome retained boolean. Both
  are valid and no health result is published by this constructor call.
- 1 replaces the opaque token by None. Exact original future-result object identity
  plus current attempt identity independently reject foreign/copied/late results;
  early results still reject because the future is unfinished. This changes no
  public result or authorization, although the original keeps an extra token fence.
- 3 alter only typing.cast's type argument; cast returns the same runtime object.
- 1 leaves an empty string instead of None after closing the connection. All future
  dispatch is already refused and repeated aclose awaits the existing close future;
  the slot is never used again and the closed connection reference is released.
- 2 change shutdown(wait=False) to wait=None (close and failed-start paths), taking
  the same non-waiting path. The normal close wait=True mutation is killed.
- 2 use wait=True/default only after executor-start RuntimeError: in valid host
  lifecycle this is first-thread startup failure, with no running thread or
  submitted worker to join; the queued WorkItem is still cancelled. Normal close
  and working-worker behavior are unchanged.

Exact final survivor IDs:

```text
custom_components.heima.v3.storage.writer_host.xǁTransactionResultǁ__post_init____mutmut_3
custom_components.heima.v3.storage.writer_host.xǁTransactionResultǁ__post_init____mutmut_4
custom_components.heima.v3.storage.writer_host.xǁTransactionResultǁ__post_init____mutmut_5
custom_components.heima.v3.storage.writer_host.xǁTransactionResultǁ__post_init____mutmut_6
custom_components.heima.v3.storage.writer_host.xǁWriterCompletionǁ__init____mutmut_1
custom_components.heima.v3.storage.writer_host.xǁWriterCompletionǁ__init____mutmut_2
custom_components.heima.v3.storage.writer_host.xǁWriterCompletionǁ__init____mutmut_3
custom_components.heima.v3.storage.writer_host.xǁWriterCompletionǁ__init____mutmut_4
custom_components.heima.v3.storage.writer_host.xǁWriterAttemptǁ__init____mutmut_1
custom_components.heima.v3.storage.writer_host.xǁWriterAttemptǁ__init____mutmut_2
custom_components.heima.v3.storage.writer_host.xǁWriterAttemptǁ__init____mutmut_3
custom_components.heima.v3.storage.writer_host.xǁWriterAttemptǁ__init____mutmut_4
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ__init____mutmut_3
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ__init____mutmut_4
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ__init____mutmut_5
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ__init____mutmut_6
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ__init____mutmut_11
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ__init____mutmut_13
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ__init____mutmut_15
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ__init____mutmut_16
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ__init____mutmut_20
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_assert_loop__mutmut_2
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_assert_loop__mutmut_3
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_assert_loop__mutmut_4
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_assert_loop__mutmut_5
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_3
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_4
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_5
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_6
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_8
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_9
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_10
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_11
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_20
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_23
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_24
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_25
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_26
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_29
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_30
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_31
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_32
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_35
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_36
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_37
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_38
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_39
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁdispatch__mutmut_92
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_submit__mutmut_6
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_submit__mutmut_8
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_submit__mutmut_10
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_execute__mutmut_8
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_execute__mutmut_9
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_execute__mutmut_10
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_execute__mutmut_11
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_execute__mutmut_12
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_execute__mutmut_14
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_execute__mutmut_24
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_execute__mutmut_25
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_execute__mutmut_26
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_execute__mutmut_27
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_execute__mutmut_31
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_execute__mutmut_32
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_execute__mutmut_33
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_execute__mutmut_34
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_require_attempt__mutmut_3
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_require_attempt__mutmut_4
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_require_attempt__mutmut_5
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_require_attempt__mutmut_6
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_require_attempt__mutmut_8
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_require_attempt__mutmut_9
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_require_attempt__mutmut_10
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_require_attempt__mutmut_11
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁwait__mutmut_2
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_2
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_8
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_9
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_10
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_11
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_14
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_15
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_16
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_17
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_19
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_20
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_21
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_22
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_24
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_25
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_26
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_27
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_29
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_30
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_31
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁsettle__mutmut_32
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁ_close_worker__mutmut_2
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁaclose__mutmut_2
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁaclose__mutmut_3
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁaclose__mutmut_4
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁaclose__mutmut_5
custom_components.heima.v3.storage.writer_host.xǁSQLiteWriterHostǁaclose__mutmut_10
```

## Supplementary mutations

`python tests/v3/mutation_writer_host.py`: **11/11 killed**, clean baseline. Targets:
TransactionResult frozen/slots, WriterAttempt frozen/slots, WriterCompletion
frozen/slots; remove transaction wait shield; remove close wait shield; accept a
copied completion with the right token; bypass pre-COMMIT result validation; retain
an orphaned WorkItem after startup failure.
Each failed for the named behavioral assertion/error, not collection failure.
Decorators lie outside mutmut's function mutation and require these supplements.

The final source campaign includes bounded event waits. The final bare-startup
failure parameter and its affected mutant rerun are included in final status and
the complete suite. No
unreviewed non-equivalent survivor remains. This does not certify HA lifecycle or
complete receipt/accounting authority.
