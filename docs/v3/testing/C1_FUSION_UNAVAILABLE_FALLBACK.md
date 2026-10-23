# C1 Fusion unavailable input fallback — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §§5.2/5.5/5.8 and Layer 0 §5.
An absent staged Sensor or Fusion input is represented by an ephemeral
`HouseFact(available=False, confidence=None)` built through its matching
generation-fenced producer port. It is never admitted to the live state
coordinator. A Fusion fallback carries the canonical empty considered-input
route; the undefined unavailable value is `None`. The caller supplies the
cycle instant and correlation id.

Five-method evidence:

- **Decision table:** Sensor fixed route, Fusion variable route, prior-cycle
  self-memory, mismatched producer claim, wrong port type, inactive producer,
  wrong expected generation.
- **Boundaries:** no accepted state before/after fallback construction;
  one empty-route digest; same fallback route across distinct causal ids.
- **MC/DC:** producer kind, exact claim type/location/owner and expected
  installed generation independently gate fallback construction.
- **Property based:** generated causal ids leave the empty Fusion route
  invariant while appearing on the resulting fact.
- **Mutation:** three selected mutants killed: wrong empty route, skipped
  expected-generation fence, and ignored claim fact-type match.

Focused 5 and full V3 3,485 passed with seed 3145 and the session-local
Hypothesis no-deadline profile (two pytest rewrite warnings). Ruff
lint/format, mypy 157 sources and diff check passed. This slice does not
install a callback or publish a synthetic fallback fact.
