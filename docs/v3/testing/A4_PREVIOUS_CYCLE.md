# A4 previous-cycle snapshot — 2026-10-22

Planning `23d3e9d`, Layer 0 §4.1, Layer 1 state identity and CA4-138/145.
`PreviousCycleOwner` holds only declared state keys and immutable `HouseFact`
references. The initial view is absent. A successful evaluation owner supplies
one explicit final outcome per declared key, including `None` for a genuinely
missing result or an unavailable fact when that was the final assertion. A
failed evaluation never calls `seal`. A generation boundary retains only
surviving, non-impacted keys; an already captured snapshot stays unchanged.
No durable history read or fabricated unavailable fact is involved. Clean
shutdown pre-hydration remains a separate A4 block and must consume a matching
single-use marker before publishing a seeded view.

Decision table: declared key + final fact → retain that fact; declared key +
`None` → absent; undeclared lookup → reject; duplicate/missing/mismatched or
future final fact → reject without replacing the prior view. At activation,
a key survives only when it remains declared **and** is not impacted. The
activation matrix independently varies both predicates (MC/DC). Boundary
tests cover empty declarations, the first cycle, duplicate/missing finals,
non-increasing ids and an exact completed instant. Hypothesis generates up
to eight final keys with arbitrary present/absent values and checks exact
membership without invented unavailable facts. Three semantic mutants were
killed: retaining impacted keys, accepting a future fact, and dropping all
final states.

Focused: 13 passed. Full V3 suite: 3,036 passed with
`PYTHONHASHSEED=3145`. Mypy: 104 V3 source files. Ruff lint/format and
`git diff --check` passed. No HA/live or process-kill test ran in this
pure mechanism block.
