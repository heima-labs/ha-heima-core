# C1 Fusion live input views — 2026-10-23

Contract: planning `0ca57a3`, Layer 0 §4.0/§4.8 and Layer 2 §§5.2/5.8.
`state_identity_key` constructs a validated exact WHAT+WHERE lookup key
equivalent to one extracted from a built state fact. Fusion input resolution
can now read current facts from `StateAcceptanceCoordinator.current` and
self-memory from a `PreviousCycleSnapshot`, both in memory. The prior view
enforces explicit declarations; absent declared memory reaches the
unavailable fallback. The caller still owns a trusted fallback producer,
the cycle lease and downstream admission.

Five-method evidence:

- **Decision table:** current and prior present; declared prior absent;
  undeclared prior key; invalid location/type key.
- **Boundaries:** first cycle's empty prior view; one sealed prior fact;
  exact same key through constructor and fact extraction.
- **MC/DC:** live transition present/absent chooses fact/fallback;
  declared/undeclared previous key determines whether the prior read is
  permitted; fact type and location independently determine exact identity.
- **Property based:** the delegated resolver's generated presence pairs
  preserve input position and availability; the existing state-identity
  property checks canonical key equality independently of metadata.
- **Mutation:** three selected mutants killed: lose location in the key,
  suppress the live current read, and suppress the sealed prior read.

Focused contract/input tests: 60 passed. Full V3: 3,480 passed with seed
3145 and the session-local Hypothesis no-deadline profile (two pytest rewrite
warnings). Ruff lint/format, mypy 156 sources and diff check passed.
