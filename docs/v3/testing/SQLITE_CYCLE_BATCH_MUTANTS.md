# Cycle fact SQL mutation review — 2026-10-16

Python 3.14.5, existing pinned mutmut. Isolated copy, temporarily set
`[tool.mutmut].only_mutate` to contracts/cycle_commit.py and
storage/sqlite_cycle_batch.py. Run `.venv-v3/bin/mutmut run --max-children 4`,
results/show for every survivor, then restore the permanent V3 scope plus these
modules. No source changed after the campaign began; no collection-error kills.

Initial 145: 81 killed, 64 survived. Inspection found missing tests for exact marker
projection fields and the namespace envelope's byte boundary. Strengthened them
and added composed clock/cycle rollback. Correct source unchanged. Fresh final:
**145 completed, 86 killed, 59 survived**; zero error/timeout/skipped/untested/
interrupted. Final survivors matched to the inspected exact diffs.

## Equivalent survivors

56 change only human-readable text of the same exception class: no changed
predicate, state, result or caller-visible contract beyond unspecified prose.
No caller matches the exception message. Exact IDs relative to
custom_components.heima.v3:

```text
contracts.cycle_commit.xǁCycleCommitMarkerǁ__post_init____mutmut_3
contracts.cycle_commit.xǁCycleCommitMarkerǁ__post_init____mutmut_4
contracts.cycle_commit.xǁCycleCommitMarkerǁ__post_init____mutmut_5
contracts.cycle_commit.xǁCycleCommitMarkerǁ__post_init____mutmut_6
storage.sqlite_cycle_batch.x__transaction__mutmut_2
storage.sqlite_cycle_batch.x__transaction__mutmut_3
storage.sqlite_cycle_batch.x__transaction__mutmut_4
storage.sqlite_cycle_batch.x__transaction__mutmut_5
storage.sqlite_cycle_batch.x__namespace__mutmut_3
storage.sqlite_cycle_batch.x__namespace__mutmut_4
storage.sqlite_cycle_batch.x__namespace__mutmut_5
storage.sqlite_cycle_batch.x__namespace__mutmut_6
storage.sqlite_cycle_batch.x__namespace__mutmut_8
storage.sqlite_cycle_batch.x__namespace__mutmut_9
storage.sqlite_cycle_batch.x__namespace__mutmut_10
storage.sqlite_cycle_batch.x__namespace__mutmut_11
storage.sqlite_cycle_batch.x__namespace__mutmut_14
storage.sqlite_cycle_batch.x__namespace__mutmut_15
storage.sqlite_cycle_batch.x__namespace__mutmut_16
storage.sqlite_cycle_batch.x__namespace__mutmut_17
storage.sqlite_cycle_batch.xǁCycleBatchResultǁ__post_init____mutmut_7
storage.sqlite_cycle_batch.xǁCycleBatchResultǁ__post_init____mutmut_8
storage.sqlite_cycle_batch.xǁCycleBatchResultǁ__post_init____mutmut_9
storage.sqlite_cycle_batch.xǁCycleBatchResultǁ__post_init____mutmut_10
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_7
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_8
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_9
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_10
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_16
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_17
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_18
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_19
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_21
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_22
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_23
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_24
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_26
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_27
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_28
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_29
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_32
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_33
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_34
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__post_init____mutmut_35
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__call____mutmut_19
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__call____mutmut_20
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__call____mutmut_21
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__call____mutmut_22
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__call____mutmut_24
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__call____mutmut_25
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__call____mutmut_26
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__call____mutmut_27
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__call____mutmut_35
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__call____mutmut_36
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__call____mutmut_37
storage.sqlite_cycle_batch.xǁCycleFactBatchWriteǁ__call____mutmut_38
```

`storage.sqlite_cycle_batch.x__namespace__mutmut_21`, `_23`, `_25` uppercase one
key (RUN_ID, CYCLE_ID, COMPLETED_AT) in a temporary validation-only envelope. Each
has exactly the same ASCII byte length as its original key. All keys remain
unique, values/depth/number checks and total canonical UTF-8 byte length remain
identical. The envelope's value/bytes are discarded; actual SQL column names and
stored marker projection are unaffected. Therefore admission and all outputs and
exceptions agree for every input. The decorated-key mutants that add four bytes
are non-equivalent and now killed by the exact-byte boundary tests. Marker.projection
keys themselves are observable and their mutations are killed, not waived.

## Supplementary mutations

`mutation_sqlite_cycle_batch.py`: **11/11 killed**, green baseline and expected
named pytest exit-1 failure (not import/no-selection errors) for each:
frozen/slots of marker/result/operation (six), omitted fact insert, omitted marker
insert, replay reported as a new mutating write, ignored changed replay contents,
and empty-cycle marker omitted. Disposable copies only, source untouched.

Multiline SQL text is not exhaustively changed by mutmut; explicit omitted-insert
seeds plus real row reads, conflict tests, failure triggers and on-disk rollback
exercise the actual transaction contract. No arbitrary score threshold. No evidence
is claimed for sealing ownership, source-ref mapping, latest index/retention, loss
validity, host dispatch or HA wiring, which remain future slices.
