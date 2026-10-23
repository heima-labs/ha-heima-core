# C1 physical-evidence Formula configuration — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §§2.4 and 5.3. The new core compiler
accepts exactly the `physical_evidence.weighted_evidence` JSON fields,
validates the nonempty bindings and each index, role, weight and false
requirement, and returns a detached immutable `PhysicalEvidenceWeightedConfig`.
Both thresholds must be positive, finite and within the finite sum of their
directional weights. This is configuration compilation only: Sensor profile
resolution, staged binding checks, group voting, formula registration and
runtime evaluation remain separate work. It makes no decision about numeric
Formula unit claims.

Five-method evidence:

- **Decision table:** valid two-source payload; extra top-level key, empty
  bindings, duplicate/boolean index, unknown role, non-boolean requirement,
  zero/negative weights, and thresholds beyond totals.
- **Boundaries:** a threshold equal to configured weight is valid; a value
  just beyond the total is rejected; overflowing finite weights are rejected.
- **MC/DC:** required-for-false and positive false weight independently gate
  a binding; each directional threshold is checked against its own sum.
- **Property based:** generated positive weights accept an equal true
  threshold with a single binding.
- **Mutation:** selected mutants killed for allowing duplicate indices,
  allowing zero true weight, and skipping finite-total validation.

Focused 14 and full V3 3,516 passed with seed 3145 and the session-local
Hypothesis no-deadline profile (two pytest rewrite warnings). Ruff
lint/format, mypy 161 sources and diff check passed.
