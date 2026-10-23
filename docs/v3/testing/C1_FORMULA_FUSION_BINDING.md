# C1 Formula/Fusion binding — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §§5.3, 5.6–5.8. A Formula candidate
resolves only through the frozen core catalog, receives a deep-frozen bounded
configuration, then runs the registered compiler and binding validator before
the candidate can be staged. The stored plan retains the formula id, semantic
implementation version, canonical configuration bytes and resolved binding.
The core validator alone declares any exact previous-cycle positions and
first-input destination rule. Staging independently verifies each temporal
reference is the rule's own output and excludes it from current-cycle DAG and
stability propagation.

Five-method evidence:

- **Decision table:** ordinary Formula versus self-memory, permission absent,
  exact permission, wrong temporal source, ordinary join versus core-declared
  first-input destination, unknown formula and bad validator result.
- **Boundaries:** one input against `min_inputs=2`; oversized 16 KiB
  configuration; first versus second input Location; empty versus one
  previous-cycle permission.
- **MC/DC:** exact position match and exact self-output identity independently
  reject temporal inputs; core destination declaration and destination equality
  independently select and validate the spatial rule.
- **Property based:** existing generated permutations of independent Fusion
  rules prove stable DAG order; the new self-memory case proves no self-edge.
- **Mutation:** nine selected Fusion mutants killed, including missing
  available-input floor, missing temporal permission and skipped first-input
  destination validation.

Focused 23 and full V3 3,409 passed with seed 3145 and the session-local
Hypothesis no-deadline profile; Ruff lint/format, mypy 149 sources and diff
check passed. Core formula implementations, compute/result validation, runtime
dwell/grace and full generation activation remain separate C1 gates.
