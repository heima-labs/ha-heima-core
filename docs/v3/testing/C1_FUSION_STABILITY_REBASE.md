# C1 unaffected Fusion stability rebase — 2026-10-24

Contract: planning `0ca57a3`, Layer 2 §2.5. A pure cutover helper carries an
unaffected Fusion rule's pending dwell or unavailable grace to a new
generation. It preserves the pending value, monotonic due time and token,
while retagging the state and deadline with the new generation id. An old
callback fails the generation fence. Mixed dwell/grace or stale deadline
ownership is rejected. This helper does not arm a timer or install state;
the lifecycle owner still must apply the cutover plan and rearm retained
deadlines at the cycle boundary.

## Five-method evidence

- **Decision table:** pending dwell, pending grace and no pending deadline
  rebase; same generation, simultaneous deadlines and mismatched old
  deadline generation reject.
- **Boundary values:** empty state versus one deadline; token 1 through 1000
  and positive due times preserve their exact values; new generation id must
  be nonempty and distinct.
- **MC/DC:** the mixed-deadline guard requires both pending and grace to
  reject; either one alone succeeds. The old-generation callback fails while
  the retagged callback succeeds with the same token.
- **Property-based:** 20 shrinkable generated token/due pairs preserve the
  deadline's due time, token and pending value after rebasing.
- **Mutation testing:** retaining the old deadline generation, clearing the
  token and bypassing the mixed-deadline guard each failed focused tests.
  Probes disabled and purged bytecode.

Focused Fusion stability tests: 12 passed. Full V3 suite: 3,639 passed with
seed 3145 and no-deadline Hypothesis profile; two benign pytest rewrite
warnings. Ruff lint/format, mypy for 174 source files and diff check passed.
No live HA or generation cutover test was run.
