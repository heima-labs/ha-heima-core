# C1 CA4-153 numeric Formula contracts — 2026-10-24

Contract: planning `668c43d`, Layer 2 §§5.3/9. Pure core compilers now
accept only the closed configurations for `numeric.difference.v1` and
`numeric.hysteresis_condition.v1`. Four-argument validators consume ordered
`FactValueContract`s and return a frozen `ResolvedFormulaPlan` containing the
compiled configuration, output contract, destination rule and exact
self-memory permission. Difference requires two current numeric inputs with
one canonical unit and output at the minuend. Hysteresis requires a numeric
source in the declared unit, its boolean previous output, exact self-memory,
same Location and strictly ordered finite thresholds.

This block exercises the pure validator boundary directly. `RegisteredFormula`
and DAG staging still use the old three-argument port; integration and the
runtime numeric computations are follow-up C1 blocks. No claim of complete
CA4-153 acceptance or live evaluation is made.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | Difference accepts same-unit numeric inputs and rejects `%` versus `°C`, wrong destination and previous-cycle input. Hysteresis accepts above/below and rejects wrong source kind/unit, non-boolean self-memory, wrong self-reference/location, malformed configuration and reversed thresholds. |
| Boundaries | Entry equal to exit rejects; strict greater/less accepts. Boolean, infinity, string and absent thresholds reject. |
| MC/DC | Difference's first and second input units independently matter; hysteresis source kind, unit, memory kind, memory position and threshold relation independently reject. |
| Property | Hypothesis varies entry and positive gap and checks all strict `above` configurations declare boolean output. |
| Mutation | Skipping difference unit equality, skipping hysteresis contract equality or accepting reversed above thresholds each failed focused tests. |

Focused tests: 18 passed. Full V3 suite: 3,770 passed with seed 3145 and two
benign pytest rewrite warnings. Ruff lint/focused format, mypy 187 sources and
diff check passed. Repository-wide Ruff format still reports the pre-existing
Fusion staging/test files. No live HA run, push or merge.
