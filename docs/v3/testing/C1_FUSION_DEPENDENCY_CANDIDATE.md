# C1: Fusion dependency candidate — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §§2.3–2.4, 5.1, 5.6–5.8. `stage_fusion_candidates` stages Sensor and non-formula Fusion output claims together, rejects duplicate `(fact_type, Location)` producers and unknown current-cycle `FactRef`s, and computes one deterministic topological order. Direct, Unanimity, WeightedQuorum and Precedence structural rules are validated. Coverage from each source Location to the destination applies to simultaneous combining strategies; Precedence permits fallback across places. Formula and previous-cycle inputs fail closed until the formula registry can validate binding and self-memory.

Five-method evidence:

- **Decision table:** Sensor/Fusion collision, missing producer, current-cycle cycle, Direct arity/location, unanimity availability floor, quorum weights/threshold/available floor, coverage, Precedence exemption, and unavailable Formula binding.
- **Boundaries:** one versus repeated input; minimum versus excessive `min_available`; positive versus out-of-range threshold; finite versus overflowing total configured weight; source covered by Room, Zone or casa.
- **MC/DC:** output id and output claim uniqueness checked independently; known ref and current-cycle edge determine DAG membership; strategy type and source coverage jointly determine Location admission.
- **Property based:** generated independent Fusion ids retain stable sorted evaluation order regardless of declaration order.
- **Mutation:** four selected mutants killed: duplicate output, dependency cycle, source coverage and unknown FactRef.

Focused 6 and full V3 3,391 passed with seed 3145 and the session-local Hypothesis no-deadline profile; Ruff lint/format, mypy 148 sources and diff check passed. This is a structural candidate only. Formula registry, stability path summaries, actual Fusion evaluation, externally owned core FactRefs and complete Layer-2 generation composition remain C1 work.
