# C1: Fusion stability path summaries — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §§5.2/5.6. `FusionRule.stability` now stages a symmetric positive `Window`, directional boolean `Stability`, or no dwell. After topological sorting, the candidate records immutable maximum cumulative delays and one deterministic responsible Fusion path separately for true and false transitions. A `None` delay means zero elapsed time; tie selection uses stable `fusion_id` order. `unavailable_grace` is permitted only through directional `Stability` on boolean strategies. The summaries are diagnostic metadata and do not arm runtime jobs.

Five-method evidence:

- **Decision table:** no dwell, symmetric dwell, directional instant-on/debounced-off, grace with boolean strategy, invalid directional stability on Direct.
- **Boundaries:** zero delay represented by `None`; 120+60 seconds yields 180 seconds; two equal five-second upstream paths choose the stable id.
- **MC/DC:** strategy kind and stability shape independently control directional admission; upstream delay and own delay independently contribute to each summary.
- **Property based:** the existing independent-rule permutation property confirms DAG order remains deterministic with summary generation.
- **Mutation:** six selected Fusion mutants killed, including omission of upstream dwell and reversal of deterministic tie selection.

Focused Fusion 9 and full V3 3,394 passed with seed 3145 and the session-local Hypothesis no-deadline profile; Ruff lint/format, mypy 148 sources and diff check passed. The Layer-2 ephemeral dwell/grace runtime owner and its Layer-0 `AtJob` callbacks remain to be implemented before active evaluation.
