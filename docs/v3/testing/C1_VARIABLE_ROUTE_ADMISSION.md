# C1 variable-route state admission — 2026-10-23

Contract: planning `0ca57a3`, Layer 0 §§4.1/5 and Layer 2 §§2.3/5.2/7.
The state coordinator now admits a bound, installed-generation analyzer
producer with an evaluated SHA-256 route. Fixed- and variable-route facts
share one live index, fingerprint comparison, diagnostic handoff and append
allocator. The caller must forward each returned transition synchronously.
No Fusion callback or active composed generation is installed by this slice.

Five-method evidence:

- **Decision table:** new route, same route/value, changed route with same
  value, invalid digest, wrong producer type, old producer generation,
  diagnostic-bearing payload.
- **Boundaries:** first transition starts at ordinal one; unchanged route
  consumes no ordinal; one route byte changed creates the next ordinal;
  malformed route is rejected before an ordinal is allocated.
- **MC/DC:** producer type and active generation independently gate admission;
  diagnostic presence invokes the sink while fingerprint equality determines
  whether an admitted fact creates a new edge.
- **Property based:** 32-byte generated digests always produce a second edge
  when one bit in their route changes at fixed value and confidence.
- **Mutation:** three selected mutants killed: ignore the route argument,
  omit duplicate suppression, and skip the variable-port type guard.

Focused state acceptance: 42 passed. Full V3: 3,471 passed with seed 3145
and the session-local Hypothesis no-deadline profile (two pytest rewrite
warnings). Ruff lint/format, mypy 155 sources and diff check passed.
