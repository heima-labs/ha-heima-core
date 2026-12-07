# HM-3a mutation evidence

HM-3a changes temporal and persistence decisions, so P-14's five techniques apply.
The focused storage tests use a decision table across closed/open metadata,
stream/process windows, retained state predecessors, complete/incomplete seed
inventories, and current/older interruption IDs. Boundary cases exercise
`end == floor` and the next representable instant, zero-length gaps, equal
global-loss instants, and a year-9999 unrepresentable deadline. Independent
condition changes cover marker predecessor presence, each seed key, current
interruption identity, and malformed boundary/seed inputs. Hypothesis properties
vary closed process ends and source-age/seed floors with seed `3145`.

The mutation run selected only
`custom_components.heima.v3.storage.metadata_retention.*` and the three slice
test files through temporary `pytest_add_cli_args_test_selection`; the setting
was restored. Initial final-code triage: 679 checked, 585 killed, 85 message-only
survivors, 9 other survivors. Tests were strengthened to assert persisted marker
and clock deletion, first-due-stream cursor selection, and a closure strictly
after last loss. Each of the 9 named non-message survivors was then rechecked
with `MUTANT_UNDER_TEST` against its focused test and failed as expected. The
unrestricted mutmut baseline is known to fail on an unrelated recovery seed
count; the selected test set avoids that baseline failure (HM2B_FIX evidence).

SQLite `STRICT`, `CHECK` and primary-key constraints make several original
type, enum, empty-ID and duplicate-boundary guards unreachable; those guards
were removed rather than tested with impossible rows. The redundant epoch
oldest-first guard was removed: the specified monotonic end rule makes due
epochs an oldest-first prefix. The final targeted rechecks do not update the
aggregate mutmut counts; 9 previously surviving mutants are resolved by tests.
