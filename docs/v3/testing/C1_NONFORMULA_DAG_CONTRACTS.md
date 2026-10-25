# C1 non-Formula DAG contract propagation — 2026-10-25

Contract: planning `1aba40d`, Layer 2 §2.3/§9. Given a previously validated
Fusion evaluation order and explicitly staged Sensor/core source contracts,
this pure pass derives each non-Formula output contract in order. Missing
upstream contracts, wrong order, duplicate output claims, previous-cycle
inputs and Formula strategies reject. It returns an immutable claim map and
does not modify its source map.

The pass is not yet invoked by `stage_fusion_candidates`. The complete C1
owner must supply typed contracts for core structured claims and use the
Formula validator path at the same topological boundary. Those two
specification clarifications are pending.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | Sensor plus explicit core source contracts propagate through two chained rules; missing upstream, reversed order, duplicate output, mixed Precedence, Formula and previous-cycle inputs reject. |
| Boundaries | One and two chained rules; exact versus incomplete evaluation order; absent versus present first source. |
| MC/DC | Input membership, output collision and temporal flag each independently change acceptance. |
| Property | Hypothesis permutes independent rules and verifies identical resulting contract maps. |
| Mutation | Skipping missing input, output collision or previous-cycle checks each failed focused tests. A Formula-only guard mutant survived because the downstream strategy resolver already rejects Formula; it is equivalent for the observed contract. |

Focused tests: 17 passed. Full V3 suite: 3,808 passed with seed 3145 and two
benign pytest rewrite warnings. Ruff lint/focused format, mypy 189 sources
and diff check passed. Repository-wide formatter still reports the two
previously committed Fusion files. No live HA run, push or merge.
