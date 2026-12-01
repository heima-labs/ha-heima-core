# I8 N1-FIX mutation evidence

The first N1 run on `4c59c3c2` was incomplete (120 killed, 96 survived,
17 no tests, 336 not checked). Its stats collection stopped at the unrelated
`test_restart_reconciles_available_orphan_once`. N1-FIX uses the focused stats
selection: the active-cycle deadline regression, notification adapter tests,
and notification outbox storage tests. All changed test files were copied into
`mutants/tests` and `mutmut-stats.json` was refreshed before the final run.

C-08 scope: `sqlite_cycle_batch` append-once key and batch insert; the new
`notification_delivery` methods for admission, before/after-commit delivery,
and terminal-phase choice. `mutmut run` selected those functions by name glob.

| Selected functions | Killed | Survived | Not checked |
|---|---:|---:|---:|
| Layer-6 notification delivery | 179 | 66 | 0 |
| SQLite append-once and batch insert | 72 | 65 | 0 |
| **Total** | **251** | **131** | **0** |

Triage of the selected functions found 60 message-only survivors. The other
71 include unchanged actuator append-once and exact-retry branches selected
with the two SQLite functions, counter multiplicity, pair-state guard
combinations, and redundant branch outcomes under atomic batch invariants.
The changed decision lines were exercised; the audit-only terminal choice,
ready-commit race, and ordinary-event-before-notification insert gained
regressions during triage. The surviving mutations are recorded here as a
coverage limit, not a claim of equivalence or a passed mutation threshold.
No numerical threshold is approved by `DEVELOPMENT_POLICY.md`.

## I8 N1-FIX2: commit while fallback is in flight

The new ordering-B test pauses the memory fallback, commits `ready`, runs
`after_batch_committed` before release, and requires one fallback call, a
`delivered` outbox row, and one delivered record. The wait for
`after_batch_committed` is bounded so a second fallback call fails the test.

With the same focused stats selection (active-cycle deadline regression,
notification adapter tests, notification outbox storage tests), mutmut results
for the two selected functions changed as follows:

| Function | Before killed | Before survived | After killed | After survived |
|---|---:|---:|---:|---:|
| `NotificationDelivery._deliver` | 13 | 12 | 15 | 10 |
| `NotificationDelivery.after_batch_committed` | 47 | 17 | 49 | 15 |

Both named race mutants are killed: `_deliver` mutant 2 changes
`pair.attempted = True` to `False`; `after_batch_committed` mutant 22 changes
`pair.committed = True` to `False`. Both survived before this test. No
production code changed. The other survivors are outside this slice's
ordering-B check.
