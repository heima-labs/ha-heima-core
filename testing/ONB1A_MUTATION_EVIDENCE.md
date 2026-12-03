# ONB-1a mutation review

Scoped `mutmut` on `derive_goal_device_needs` generated 144 mutants: 139 killed,
five survived. The first runner attempt stopped in the unrelated
`test_failed_active_batch_retries_same_queue_before_new_intake` smoke test;
the completed run selected the two changed test files. The temporary test
selection was restored.

- Survivor 28 changes a `typing.cast` type argument; it has no runtime effect.
- Survivors 97 and 103 changed `continue` to `break` for an invalid bundle
  member. A later valid member test fails under each mutant; both are killed.
- Survivor 68 guarded a non-dict Layer-5 payload, which the decoder cannot
  return. The redundant guard was removed.
- Survivor 121 changed a `None` sentinel to an empty string in the missing
  configuration branch. The branch was removed by nesting the trigger read
  under the configuration-object check.

S1–S3 fail on `06017895` for the expected `TypeError` and `AttributeError`;
S4–S6 passed there and cover candidate composition. S7 remains in ONB-2.
