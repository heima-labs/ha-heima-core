# C1 multi-instant durable readers — 2026-10-27

## Contract and regression

Planning `c9a4dd8a`, Layer 0 §3.5 (`L0-CYCLE-INSTANT`), §4.4 (`L0-OBSERVATION-COVERAGE`) and §4.6 (`L0-RETRY-QUEUE`). A committed fact can precede its cycle's `CycleCommitMarker.completed_at`. The history selection, retention inventory and global baseline-coverage reader incorrectly required exact equality. Three regression tests failed on that rule before the fix.

Each reader now validates the marker instant and rejects a fact only when `HouseFact.when` is after it. History selection retains the fact's real time for interval ordering and predecessor lookup. Retention uses the same fact time for pruning. Global baseline coverage starts at the acknowledged seed fact time, not the later cycle-completion marker. A fact after the marker remains rejected; a marker with an invalid instant fails validation. The readers do not claim a historical lower bound or complete coverage from the marker alone.

## Five-method evidence

| Method | Cases |
|---|---|
| Decision table | Fact before marker → accepted by all three readers; equal → accepted by existing fixtures; fact after marker → rejected; missing/orphan marker → existing fail-closed test. |
| Boundary values | Earlier/later completion markers, including 0–6 seconds of generated delay; a marker before the fact is the invalid side. |
| MC/DC | The history/retention validation disjunctions vary order, stream/type and upper time independently through existing corruption tests plus the new before/after marker tests. Global seed's single upper-bound decision is exercised in both directions. |
| Property-based | Twelve generated marker delays, seed 3145, preserve an event fact's own instant in the history query. Existing generated predecessor, pruning and global-seed boundary properties also ran in the full suite. |
| Mutation | `python tests/v3/mutation_multi_instant_history_read.py`: green baseline, 3/3 equality-restoring mutants killed. Updated `mutation_history_record_selection.py`: 4/4 existing mutants killed, including bypass of the new marker upper bound. |

## Verification

- Focused history, pruning and global coverage suites: 37 passed.
- Full V3 suite: 4,572 passed with Hypothesis seed 3145.
- Ruff lint/format, mypy on 250 sources and `git diff --check` passed.
- No live HA test. This is durable-reader behavior against local SQLite.
