# C1 Fusion runtime cutover application — 2026-10-24

Contract: planning `0ca57a3`, Layer 2 §2.5. A serialized cutover adapter
accepts the prepared Layer-2 plan and old Fusion runtime states. It cancels
jobs for changed/removed rules, rebases and rearms only retained rules, and
returns an immutable map for the new owner. A rule with an unrepresentable
deadline loses its own pending state and reports the failure; other retained
rules continue. Overlap between cancel and retain sets, or an old runtime
id omitted by the plan, rejects before scheduling. The caller must still
commit the composed manifest, swap owners between cycles and install the
returned map; this adapter alone is not activation.

## Five-method evidence

- **Decision table:** one retained dwell plus one cancelled grace; old
  callbacks are inert and only the rebased callback is delivered. An
  unrepresentable retained rule coexists with another valid retained rule.
  Overlapping/omitted plan ids reject.
- **Boundary values:** zero versus one old runtime state; zero versus one
  retained arm; one failed and one successful arm near the time upper bound.
- **MC/DC:** cancel and retain membership independently decide timer action;
  a missing old state versus a present one selects cancellation versus
  rebase. An unrepresentable result adds one failure without altering the
  other retained state.
- **Property-based:** 20 generated token/due pairs retain their exact token
  and due time across the generation change, with shrinkable examples.
- **Mutation testing:** dropping changed-rule cancellation, retained-state
  storage or failure reporting each failed focused tests. Probes disabled
  and purged bytecode.

Focused cutover/deadline tests: 18 passed. Full V3 suite: 3,649 passed with
seed 3145 and no-deadline Hypothesis profile; two benign pytest rewrite
warnings. Ruff lint/format, mypy for 175 source files and diff check passed.
No live HA or durable composed-generation cutover test was run.
