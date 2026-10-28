# P-12 runtime pass B classification

Only simple `if type(element) is not C: raise TypeError` blocks were selected
where a loop iterated a typed `tuple`, `list`, `set`, `frozenset` or mapping
whose element annotation already fixed `C`.

| Classification | Guards | Reason |
|---|---:|---|
| Removed | 56 | Typed loop elements; internal misuse rejection only |
| Kept | 0 | No candidate required a value-contract or trust-boundary check |
| Deferred to D for mypy narrowing | 0 | Mypy remained green |

10 misuse-only test cases removed. Full V3: 4,718 passed (seed 3145);
Ruff lint/format and mypy on 268 sources passed. No live HA test or
mutmut run (misuse-only refactor). Baseline: 1,677 → 1,565 guards;
no-production-importer count unchanged at 41.
