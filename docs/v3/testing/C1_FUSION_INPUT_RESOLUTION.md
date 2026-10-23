# C1 Fusion input resolution — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §§5.3/5.6/5.8. One staged Fusion
rule resolves its `FactRef`s in configured order. Current refs read the
current in-memory view; validated formula self-memory reads the sealed
previous-cycle view. A missing fact becomes a caller-built unavailable fact
in its fixed position, without admission or publication. Exact type/location
and unavailable fallback shape are checked. The cycle owner must bind the
ports to actual in-memory snapshots and a trusted staged producer.

Five-method evidence:

- **Decision table:** present current and previous facts; either one missing;
  available, wrong-address, or wrong-type fallback; wrong-address present
  fact; nonself and nonformula temporal refs.
- **Boundaries:** one ref and two refs; first-ever missing prior memory;
  either fixed position missing while the other remains present.
- **MC/DC:** temporal flag chooses exactly one read view; strategy kind,
  output type and output location independently gate temporal self-memory;
  concrete fact, availability and exact address gate the fallback/result.
- **Property based:** generated presence/absence pairs preserve sequence
  arity, address order and each position's availability.
- **Mutation:** three selected mutants killed: swap the two read views,
  accept an available fallback, and omit fact-type matching.

Focused 6 and full V3 3,477 passed with seed 3145 and the session-local
Hypothesis no-deadline profile (two pytest rewrite warnings). Ruff
lint/format, mypy 156 sources and diff check passed. No callback or
active composed generation is installed by this slice.
