# C1 Formula result boundary — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §5.3 and Layer 1 §3/§4. The pure
evaluator calls a staged Formula only when enough of its fixed ordered inputs
are available. It still passes unavailable members to `compute` in place.
`None` means ordinary unavailability. A declared result variant is checked
against its registered confidence mode, its value is validated by Layer 1,
and confidence is calculated from the declared population, dispersion or
selected available input. Invalid results and formula exceptions produce
an unavailable result with `contract_violation=True` for the caller's Layer-0
producer diagnostic.

Five-method evidence:

- **Decision table:** below/at input floor, `None`, three valid result modes,
  wrong variant, malformed value and compute exception.
- **Boundaries:** available count zero/one, invalid inherited index equal to
  input count, zero categorical total, support above total, negative dispersion.
- **MC/DC:** mode and variant independently select a valid result; selected
  inherited source must be both in range and available; categorical population
  requires finite ordered support and positive total.
- **Property based:** generated confidence in `[0,1]` is inherited unchanged.
- **Mutation:** six selected Formula mutants killed, including calling compute
  below its floor, accepting an invalid inherited index and skipping Layer-1
  value validation.

Focused 26 and full V3 3,425 passed with seed 3145 and the session-local Hypothesis
no-deadline profile; Ruff lint/format, mypy 149 sources and diff check passed.
This result boundary does not yet emit a `HouseFact` or connect the active
Fusion cycle and diagnostic owner.
