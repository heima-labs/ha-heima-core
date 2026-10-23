# C1 Fusion deadline settlement — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §5.2 and Layer 0 §3.1. Replacing a
Fusion candidate withdraws the old deadline even if the new due instant is
unrepresentable. The adapter already canceled that stale timer. The new
settlement step returns a runtime state with no pending/grace deadline on
unrepresentable arm while preserving `next_token`, so a later arm cannot
reuse a callback token. It also returns the failure for diagnostics. A
successful arm retains the exact planned state.

Five-method evidence:

- **Decision table:** initial successful arm, replacement with representable
  due, replacement with unrepresentable due, cancellation without arm.
- **Boundaries:** at the final second of year 9999, an old 0.5-second arm
  fits while a new 3-second arm does not; the old timer is canceled.
- **MC/DC:** presence of a new arm and representability independently decide
  whether state may remain pending; cancellation intent independently
  withdraws the old job.
- **Property based:** the existing generated positive-delay property still
  confirms that representable elapsed jobs never arm early.
- **Mutation:** three selected mutants killed: retain unarmed pending state,
  reset token counter, and ignore the representability failure.

Focused 8 and full V3 3,493 passed with seed 3145 and the session-local
Hypothesis no-deadline profile (two pytest rewrite warnings). Ruff
lint/format, mypy 158 sources and diff check passed. The DAG owner must
record the returned settlement state and diagnostic before publication.
