# C1 Fusion rule step — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §§5.2/5.3/5.6/5.8. A step for
one staged Fusion rule reads its current and sealed previous-cycle inputs,
uses authentic unavailable fallbacks, resolves the registered formula when
declared, builds a generation-fenced analyzer candidate and advances its
ephemeral dwell/grace state against the last actually committed output. A
stale deadline token/generation exits before input resolution. The step
returns a candidate and stability intents; it does not arm a timer, admit
a state transition or forward a fact.

Five-method evidence:

- **Decision table:** available direct input, missing input, same committed
  fingerprint, positive dwell, valid due callback after input withdrawal,
  stale callback.
- **Boundaries:** first uncommitted output; same fingerprint after one
  committed output; dwell before and at its five-second deadline.
- **MC/DC:** callback presence and token/generation match independently
  decide early exit; current input presence controls fallback; last committed
  state and raw availability control commit versus pending behavior.
- **Property based:** generated boolean Sensor values preserve the exact
  DirectStrategy value and confidence in the candidate.
- **Mutation:** three selected mutants killed: skip stale callback fence,
  ignore last committed state and use the output port for a missing input.

Focused 6 and full V3 3,491 passed with seed 3145 and the session-local
Hypothesis no-deadline profile (two pytest rewrite warnings). Ruff
lint/format, mypy 158 sources and diff check passed. The DAG cycle owner,
timer application and state forwarding remain open.
