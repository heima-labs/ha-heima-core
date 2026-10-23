# C1 Fusion elapsed AtJob adapter — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §5.2 and Layer 0 §3.1. A Fusion
deadline intent becomes one `AtJob` with `basis="elapsed"`, owner
`layer2.fusion` and job id equal to the fusion id. Its due EvidenceInstant
is derived from the paired cycle clock and the remaining monotonic duration.
Replacing or withdrawing an intent cancels the previous arm. The callback
passes the captured deadline, including token and generation, to the Layer-2
owner for a fresh targeted evaluation; the adapter never commits the old
candidate. An unrepresentable due returns diagnostic input without an arm.

Five-method evidence:

- **Decision table:** initial arm, replacement, cancellation without
  replacement, unrepresentable due and delivered old/new callbacks.
- **Boundaries:** positive versus zero/expired delay; ordinary date versus
  year-9999 overflow; one arm versus two sequential arms for the same id.
- **MC/DC:** cancel intent and new arm independently determine scheduler
  actions; representable due and callable callback independently gate arm.
- **Property based:** generated positive durations never produce an early
  monotonic timer delay beyond microsecond projection tolerance.
- **Mutation:** three selected mutants killed for wall-clock basis, omitted
  cancellation and lost owner callback.

Focused 6 and full V3 3,465 passed with seed 3145 and the session-local
Hypothesis no-deadline profile; Ruff lint/format, mypy 155 sources and diff
check passed. Callback-to-DAG reevaluation and active generation composition
remain open.
