# C1 exact fact-consumer impact classification

Planning `aa8ed5b` was clean and read only. Layer 0 §4.7 and Layer 1 §3 own this
slice. A pure classifier now compares an existing consumer's exact declared
fact binding against active and candidate producer value contracts and execution
fingerprints. A missing producer or changed type, unit, vocabulary or structured
schema is `breaking`; unchanged contract with changed execution semantics is
`semantic_only`; an exact match emits no entry. A mismatched active binding is
rejected rather than presented as an ordinary candidate impact. This block
does not enumerate Layer-3–7 declarations or claim a complete impact preview.

Regression first: the focused test failed at import because the classifier did
not exist. The decision table covers exact, semantic-only, contract-only,
combined and missing-producer cases. Boundaries include empty fingerprints,
malformed source claims, and schema `v1` versus `v2`. Independent conditions
were varied with other inputs fixed: candidate presence, contract equality and
execution-fingerprint equality each changed the result; contract change takes
priority over a simultaneous semantic change. A seeded Hypothesis property
varies the execution fingerprint and asserts exact equality is the only
unaffected case. Three temporary source mutations (inverted contract equality,
inverted semantic equality and missing-producer misclassification) were each
killed by the focused tests and restored.

Focused: 14 passed. Full V3: 3,876 passed with Hypothesis seed 3145. Ruff lint
and focused format passed; mypy passed for 194 sources. `git diff --check`
passed. No live HA test, planning edit, push or merge. Next: resolve real
consumer declaration inventories to exact producer signatures, aggregate
per-consumer causes, and feed the canonical composed impact preview. Calendar
archive upgrade invalidation and per-consumer diagnostics remain bootstrap work.
