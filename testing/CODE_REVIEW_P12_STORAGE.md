# P-12 storage classification

Scope: `storage/` except `decode_*`, `read_*` and codecs. Typed writer,
owner, callback and record inputs now rely on mypy; malformed-type-only
test rows were removed. Semantic failure and fail-closed tests use invalid
values or mismatched receipts.

| Classification | Guards | Reason |
|---|---:|---|
| Removed | 193 `if`/`raise TypeError` guards | Declared internal collaborator, record, result or callback types |
| Kept as conditional TypeError | 0 | None meet P-12 exceptions in this package scope |
| Kept as private-constructor TypeError | 10 | Approved construction entry points |
| Kept exact-type atoms | 65 | Decoded SQLite rows/archive JSON, canonical projection and variant/value checks |

47 misuse-only test cases/rows removed. Full V3: 4,649 passed (seed 3145);
Ruff lint/format and mypy on 268 sources passed. Code-economy baseline:
1,193 → 790 guards; no-production-importer count stayed 41. No live HA
or mutmut run for this internal cleanup.
