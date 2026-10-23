# C1 Fusion targeted DAG order — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §§5.2/5.6/5.8. Fusion staging
freezes, for each rule, its own id and all same-cycle downstream ids in
topological order. A deadline callback can use this order to recompute its
rule and dependents against current in-memory facts. A `previous_cycle`
self-reference contributes no edge. This is staging metadata; callback
execution, fact publication and generation composition remain open.

Five-method evidence:

- **Decision table:** root with no descendants; linear chain; diamond with
  one shared descendant; independent sibling; temporal self-memory.
- **Boundaries:** one rule yields only itself; seven-rule generated chain
  yields every suffix; diamond includes its join once.
- **MC/DC:** an unseen direct/transitive dependent enters the closure while
  an already seen diamond join does not; membership in the closure independently
  decides whether a topologically ordered rule is in the frozen result.
- **Property based:** generated chain length 1–7 preserves every topological
  suffix regardless of reverse registration order.
- **Mutation:** three selected mutants were killed: omit the root, skip
  descendants, and invert output selection.

Focused Fusion staging: 15 passed. Full V3: 3,467 passed with seed 3145 and
the session-local Hypothesis no-deadline profile (two pytest rewrite warnings).
Ruff lint/format, mypy 155 sources and diff check passed. The formatting pass
also normalized existing layout in the two touched files.
