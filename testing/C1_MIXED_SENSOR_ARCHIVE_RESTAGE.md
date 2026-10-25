# C1 mixed Sensor archive restage

Owning contract: planning `1aba40d`, Layer 2 §2.3, §3.3 and §9; Layer 0 §4.7.
The supported Layer-2 restager now dispatches Mapping, Numeric and Bucket
Sensor definitions in stored order. Numeric/Bucket definitions require an
explicit current core unit registry and fresh HA source-unit snapshot. The
whole candidate is restaged once and its canonical definition and resolved
execution are compared to the archived fingerprint. Other Sensor variants
still reject at this restart boundary.

Decision table: Mapping-only needs neither unit input; mixed inventory with
both inputs accepts when units match; missing registry, missing unit snapshot,
or changed HA unit rejects. Both possible orders of a Mapping and Numeric
Sensor preserve the original order, value contracts and fingerprint.
Boundary cases cover an empty unit snapshot, an exact unit and a different
unit. MC/DC: registry presence and source-unit snapshot presence independently
change the quantitative admission decision; interpretation type changes the
dispatch while all other archive fields are held fixed. Hypothesis generates
both Sensor order permutations and checks the original order/fingerprint.

Three temporary source mutants were killed by the focused restage tests:
reverse the decoded order, skip the snapshot presence guard, and route a
Numeric Sensor to the Mapping decoder. The snapshot mutant initially survived;
the test was strengthened to cover registry-present/snapshot-absent separately.
Each source edit was restored before the final run. Focused restage: 7 passed;
full V3 suite: 3,822 passed, seed 3145, with two benign rewrite warnings.
Ruff lint/focused format, mypy 191 sources and diff check passed. A focused
run overlapped a temporary mutation and failed for that expected transient
source state; the sequential rerun passed. No live HA test, push, merge or
planning edit.
