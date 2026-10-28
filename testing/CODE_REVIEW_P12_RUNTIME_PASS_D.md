# P-12 runtime pass D classification

Resolved narrowing candidates after passes A–C. Five internal identifier
helpers were tightened from `object` to `str`; optional typed inputs were
handled by their existing `None` branches.

| Classification | Guards | Reason |
|---|---:|---|
| Removed | 20 | Internal `object` helper or redundant optional/union misuse rejection |
| Kept as value rule | 2 | Integer byte budget and presence of a state key; `ValueError` |
| Kept at untyped boundary | Remaining | Formula configuration/callback payloads, raw HA interpretation and ingress, canonical JSON values |
| Kept as type/variant selection | Remaining | Union variants choose distinct semantic behavior, or guard a declared value schema |
| Deferred by mypy | 0 | Tightened annotations and optional branches type-check |

Eight misuse-only test cases/rows were removed. Full V3: 4,696 passed
(seed 3145); Ruff lint/format and mypy on 268 sources passed. Baseline:
1,233 → 1,193 guards; no-production-importer count stayed 41.
No live HA or mutmut run for this internal refactor.
