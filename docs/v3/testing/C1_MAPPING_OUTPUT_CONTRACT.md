# C1 CA4-154 Mapping output contract — 2026-10-25

Contract: planning `1aba40d`, Layer 2 §§2.3/3.2/4/9. Staging now accepts a
nonempty set of exact boolean outputs or distinct nonempty string outputs.
`NO_DEFAULT` keeps an unknown raw value unavailable. `None`, numeric/object
values, mixed boolean/string outputs, empty sets and duplicate categories
reject before generation cutover. Archived Mapping Sensors use the same rule
when decoded; invalid stored outputs reject. A staged Sensor candidate exposes
an immutable `(fact_type, Location) -> FactValueContract` map. Numeric Sensor
contracts use their canonical unit; Bucket and Calendar contracts use their
closed category labels; core Person evidence is boolean.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | Boolean and categorical mappings accept; null/numeric/object, mixed, empty and duplicate string output sets reject. Explicit false and `NO_DEFAULT` have distinct read behavior. Archive tampering with null/numeric prepared outputs rejects. |
| Boundaries | One output versus zero; one category versus duplicate category; `default=False` versus `NO_DEFAULT` versus forbidden `None`. |
| MC/DC | Output primitive type, common domain and category uniqueness each independently change staging acceptance while the other conditions hold. |
| Property | Hypothesis varies boolean raw maps and category vocabularies; exact reads and contract identity survive key-order reversal. |
| Mutation | Removing mapped-output type, category uniqueness and mixed-domain guards each failed focused tests. |

Focused Mapping/Sensor/archive tests: 85 passed. Full V3 suite: 3,776 passed
with seed 3145 and two benign pytest rewrite warnings. Ruff lint/focused
format, mypy 188 sources and diff check passed. Repository-wide formatter
still reports the two pre-existing Fusion files. No live HA run, push or merge.

The CA4-153 Formula registry/DAG contract propagation remains open; this
block supplies the Sensor side and resolves the prior Mapping ambiguity.
