# C1 transitive Layer-2 fact-consumer impact

Planning `aa8ed5b` remained clean and read only. Layer 0 §4.7 owns the
composed-generation dependency classification; Layer 2 Fusion inputs and the
existing `compare_layer2_candidates` delta supply this slice. A candidate
Fusion can retain its own execution fingerprint when an upstream Sensor changes.
The new pure adapter exposes the affected Fusion output claims as exact source
keys. The consumer aggregator accepts those keys explicitly and the existing
classifier marks an unchanged value contract `semantic_only`. A missing producer
or changed contract still wins as `breaking`. Staged producer signatures are
never modified. This is only Layer-2 Sensor/Fusion propagation; other producer
and consumer kinds remain separate work.

Regression first: a new test failed because the explicit impacted-source
argument did not exist. Decision table: exact match, presentation-only change,
unrelated Sensor change, upstream Sensor semantic change, Fusion's own semantic
change, output value-contract change, and removed Fusion. Boundaries: empty
impact set, one impacted Fusion, a newly added Fusion with no active source,
and one removed source. MC/DC: the adapter's membership gate is tested true
and false while a candidate Fusion exists. The classifier's candidate-presence,
contract-equality, own-fingerprint and upstream-impact gates are varied in
the table; active producer absence rejects before classification. A seeded
Hypothesis property varies Sensor reliability across the valid interval and
asserts that only its semantic change yields a consumer entry. Three temporary
source mutants were killed and restored: invert affected-Fusion membership,
omit the aggregator's upstream flag, and omit the classifier's upstream branch.

Focused: 33 passed across the adapter, aggregator and classifier. Combined full
V3 suite: 3,898 passed with Hypothesis seed 3145. Ruff lint, focused format,
mypy 198 sources and `git diff --check` passed. No live HA test, planning edit,
push or merge.
