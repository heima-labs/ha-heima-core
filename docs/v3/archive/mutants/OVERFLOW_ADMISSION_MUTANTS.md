# Overflow admission mutation review — 2026-10-16

## Scope and result

Fresh mutmut campaign against `runtime/overflow_admission.py` only (Python 3.14.5,
existing pinned mutmut). In an isolated copy, temporarily narrow
`[tool.mutmut].only_mutate` to that file and run
`.venv-v3/bin/mutmut run --max-children 4`, then `mutmut results` and `mutmut show`
for each survivor. Restore the permanent V3 scope afterwards. Final full tests:
1913 green, focused 49 green. No failed baseline or collection-error kill counted.

Initial 305: 216 killed, 89 survived. Inspection found meaningful missing tests
for accumulation of existing/new losses across multiple streams and equality of
loss time with incoming time. Added contract tests; production source unchanged.
Fresh final 305: **220 killed, 85 survived**, zero timeout/error/skipped/untested/
interrupted. Every final survivor was inspected against its diff.

## Equivalent survivors

84 mutate only the human-readable argument of the same TypeError/ValueError:
None, decorated text, lower case or upper case. The decision, exception class,
returned state and side effects are unchanged. No contract/caller matches the
exception prose, so tests assert type/rejection, not these messages. Exact IDs
below (module prefix `custom_components.heima.v3.runtime.overflow_admission.`):

```text
xǁOverflowEntryǁ__post_init____mutmut_3
xǁOverflowEntryǁ__post_init____mutmut_4
xǁOverflowEntryǁ__post_init____mutmut_5
xǁOverflowEntryǁ__post_init____mutmut_6
xǁOverflowEntryǁ__post_init____mutmut_10
xǁOverflowEntryǁ__post_init____mutmut_11
xǁOverflowEntryǁ__post_init____mutmut_12
xǁOverflowEntryǁ__post_init____mutmut_13
xǁOverflowEntryǁ__post_init____mutmut_16
xǁOverflowEntryǁ__post_init____mutmut_17
xǁOverflowEntryǁ__post_init____mutmut_18
xǁOverflowEntryǁ__post_init____mutmut_19
xǁOverflowEntryǁ__post_init____mutmut_22
xǁOverflowEntryǁ__post_init____mutmut_23
xǁOverflowEntryǁ__post_init____mutmut_24
xǁOverflowEntryǁ__post_init____mutmut_25
xǁOverflowEntryǁ__post_init____mutmut_30
xǁOverflowEntryǁ__post_init____mutmut_31
xǁOverflowEntryǁ__post_init____mutmut_32
xǁOverflowEntryǁ__post_init____mutmut_33
xǁOverflowEntryǁ__post_init____mutmut_36
xǁOverflowEntryǁ__post_init____mutmut_37
xǁOverflowEntryǁ__post_init____mutmut_38
xǁOverflowEntryǁ__post_init____mutmut_39
xǁOverflowEntryǁ__post_init____mutmut_41
xǁOverflowEntryǁ__post_init____mutmut_42
xǁOverflowEntryǁ__post_init____mutmut_43
xǁOverflowEntryǁ__post_init____mutmut_44
xǁ_LossAccountingǁ__init____mutmut_3
xǁ_LossAccountingǁ__init____mutmut_4
xǁ_LossAccountingǁ__init____mutmut_5
xǁ_LossAccountingǁ__init____mutmut_6
xǁ_LossAccountingǁ__init____mutmut_10
xǁ_LossAccountingǁ__init____mutmut_11
xǁ_LossAccountingǁ__init____mutmut_12
xǁ_LossAccountingǁ__init____mutmut_13
xǁ_LossAccountingǁ__init____mutmut_16
xǁ_LossAccountingǁ__init____mutmut_17
xǁ_LossAccountingǁ__init____mutmut_18
xǁ_LossAccountingǁ__init____mutmut_19
xǁ_LossAccountingǁ__init____mutmut_26
xǁ_LossAccountingǁ__init____mutmut_27
xǁ_LossAccountingǁ__init____mutmut_28
xǁ_LossAccountingǁ__init____mutmut_29
xǁ_LossAccountingǁ__init____mutmut_31
xǁ_LossAccountingǁ__init____mutmut_32
xǁ_LossAccountingǁ__init____mutmut_33
xǁ_LossAccountingǁ__init____mutmut_34
x__validate_entries__mutmut_4
x__validate_entries__mutmut_5
x__validate_entries__mutmut_6
x__validate_entries__mutmut_7
x__validate_entries__mutmut_11
x__validate_entries__mutmut_12
x__validate_entries__mutmut_13
x__validate_entries__mutmut_14
x__validate_entries__mutmut_17
x__validate_entries__mutmut_18
x__validate_entries__mutmut_19
x__validate_entries__mutmut_20
x__validate_entries__mutmut_22
x__validate_entries__mutmut_23
x__validate_entries__mutmut_24
x__validate_entries__mutmut_25
x_plan_overflow_admission__mutmut_3
x_plan_overflow_admission__mutmut_4
x_plan_overflow_admission__mutmut_5
x_plan_overflow_admission__mutmut_6
x_plan_overflow_admission__mutmut_8
x_plan_overflow_admission__mutmut_9
x_plan_overflow_admission__mutmut_10
x_plan_overflow_admission__mutmut_11
x_plan_overflow_admission__mutmut_14
x_plan_overflow_admission__mutmut_15
x_plan_overflow_admission__mutmut_16
x_plan_overflow_admission__mutmut_17
x_plan_overflow_admission__mutmut_25
x_plan_overflow_admission__mutmut_26
x_plan_overflow_admission__mutmut_27
x_plan_overflow_admission__mutmut_28
x_plan_overflow_admission__mutmut_31
x_plan_overflow_admission__mutmut_32
x_plan_overflow_admission__mutmut_33
x_plan_overflow_admission__mutmut_34
```

`x_plan_overflow_admission__mutmut_88` changes `payload_bytes + losses.byte_size`
to subtraction at the final protected-item loop. At that point marker bytes are
always zero: an existing global excludes streams at validation; otherwise the
preceding over-capacity branch collapses all nonempty streams globally, clearing
the stream dict and setting byte_size to zero. If not over capacity, the loop
cannot execute either way because marker bytes are nonnegative. Every iteration
of the loop calls irreducible, preserving zero. Thus addition/subtraction agree
on all admitted inputs. This is local control-flow equivalence, not a waived
observable defect.

## Semantic supplements

`tests/v3/mutation_overflow_admission.py`: baseline green, **13/13 killed** by
named behavioral tests with pytest exit 1 (not import/selection failures): frozen
and slotted index/plan (four), swapped ordinary tiers, ignored marker cost, dropped
loss declaration, ordinary loss wrongly advancing global invalidation, boundary
loss starting too late, double-charged global reserve, omitted replaced markers,
oversized protected state treated as ordinary event, and stream markers retained
after global replacement. Isolated disposable copies leave production unchanged.

No arbitrary numerical mutation gate is inferred. These results cover a pure
plan, not live queue application, in-flight writer races, SQL or HA adapters.
