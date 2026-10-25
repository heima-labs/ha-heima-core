# C1 numeric Formula pure execution — 2026-10-25

Contract: planning `1aba40d`, Layer 2 §5.3/§9. `numeric.difference.v1`
computes minuend minus subtrahend only from two available finite numeric
facts. It selects the lower input confidence, ties toward the minuend.
`numeric.hysteresis_condition.v1` requires a current numeric source: at entry
or exit boundaries it establishes a boolean without memory; strictly inside
the band it uses only an available boolean previous output and selects the
lower confidence, ties toward the numeric source. An unavailable or malformed
current value always abstains. The core functions return
`InheritedFormulaResult` or `None`; they perform no I/O or history lookup.

This pure computation block does not register the formulas or activate their
plans. The four-argument validator/DAG wiring is still pending the staged
core-claim and self-memory contract clarifications recorded in
`WORKING_CONTEXT.md`.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | Difference with both numeric inputs succeeds; unavailable or wrong-type input abstains. Above/below entry and exit boundaries establish true/false with unavailable memory; middle-band memory is required. |
| Boundaries | Exactly 400/300 for above and 300/400 for below; 350 middle band; equal versus unequal input confidence. |
| MC/DC | Each difference input's availability independently changes result; hysteresis current availability and memory availability independently change middle-band result. |
| Property | Hypothesis varies the entire above exit region and boolean memory, showing output remains false independent of memory. |
| Mutation | Ignoring missing difference input, changing confidence tie, and ignoring missing hysteresis source each failed focused tests. |

Focused numeric Formula binding/execution tests: 33 passed. Full V3 suite:
3,791 passed with seed 3145 and two benign pytest rewrite warnings. Ruff
lint/focused format, mypy 188 sources and diff check passed. Repository-wide
formatter still reports the two previously committed Fusion files. No live
HA run, push or merge.
