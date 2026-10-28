# P-12 runtime pass C classification

Compound guard atoms were simplified only where the checked value had a
matching declared type (parameter, field, or typed loop element).

| Classification | Count | Reason |
|---|---:|---|
| Removed entire compound guards | 74 | Every atom was redundant internal type rejection |
| Split compound guards | 105 | Removed redundant type atoms; preserved value rules |
| Removed atoms total | 262 | Redundant declared-type checks |
| Kept semantic checks | 19 | Nonempty, range, identity, membership or callable value rules; `ValueError` |
| Restored semantic type/value checks | 4 | PlannedAbsence flags, signal version, HA tracker count, Formula min_inputs |
| Deferred to D by mypy | 0 | Mypy had no narrowing errors |

14 misuse-only test cases/rows removed. Full V3: 4,704 passed (seed 3145);
Ruff lint/format and mypy on 268 sources passed. Baseline: 1,565 → 1,233
guards; no-production-importer count unchanged at 41. No live HA or mutmut
run for this misuse-only refactor.
