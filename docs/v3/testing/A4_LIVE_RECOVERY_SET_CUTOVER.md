# A4 live Recovery set cutover — 2026-10-22

Contract: planning `0ca57a3`, Layer 0 §§7.1/7.3/7.4 and Layer 2 §2.5. The checkpoint owner now accepts one prepared complete replacement observation set after the previous write has settled. It stages the new critical projections and retains a target only when its actuator/channel is still a member and both the resolved execution fingerprint and recovery policy match. The next periodic checkpoint replaces the old membership and target partition atomically. A failed or active prior write blocks cutover so an uncertain snapshot cannot be silently skipped. The caller must invoke this only after composed-generation activation; that activation coordinator is not yet implemented.

Five-method evidence:

- **Decision table:** retained channel + matching fingerprint + matching policy retains target; any absent or mismatched condition drops it; active prior write rejects cutover; settled prior write permits it; empty replacement set removes all old critical entries.
- **Boundary values:** empty set; one actuator channel; old versus new generation; one active attempt; one settled attempt; same/changed fingerprint and same/changed policy.
- **MC/DC:** three independent booleans (member present, fingerprint match, policy match) are generated in all eight combinations; each can alone change target retention with the other two held true. The active/pending guard has an active-write case and a settled case.
- **Property based:** 12 seeded Hypothesis examples generate the three booleans and assert the durable target count is one exactly when all three hold.
- **Mutation testing:** isolated-copy `mutation_recovery_generation_cutover.py` killed 4/4 selected mutants: allow in-flight cutover, retain removed member, accept wrong fingerprint/policy, and reuse old critical entries.

The live-cutover regression failed against the prior code because the checkpoint owner had no cutover operation. Focused checkpoint/recovery tests: 21 passed before the generated matrix; full V3 after it: 3,277 passed with the session-local Hypothesis no-deadline profile for pre-existing SQLite timing variability. Ruff lint/format, mypy 133 sources and diff check passed. C1 still needs to build the complete set and resolved channel map, and the active composition coordinator must apply it between cycles.

## Immediate-write invalidation addendum — 2026-10-22

An immediate return-to-normal checkpoint after a generation cutover must not rewrite a target invalidated by that cutover. The immediate target snapshot now tracks the still-compatible subset of the last durable target snapshot. Each successive cutover filters that subset, so reverting a channel fingerprint before the next write cannot resurrect an invalidated target. A successful checkpoint resets the immediate subset to exactly what it durably wrote. Ordinary newly staged targets remain queued for the periodic tick.

Five-method evidence:

- **Decision table:** matching target survives a cutover; mismatched target is dropped; immediate normal writes only the retained durable subset; a second cutover restoring the old fingerprint still leaves a previously dropped target absent.
- **Boundary values:** one durable target, one invalidating cutover, two consecutive cutovers, and the immediate write before any periodic tick.
- **MC/DC:** the prior member/fingerprint/policy matrix isolates each retention condition; the new immediate and consecutive-cutover cases isolate the choice of eligible source snapshot.
- **Property based:** the existing seeded three-boolean generated test covers all retention combinations at periodic settlement; the new temporal regressions cover the immediate path that the generated test did not exercise.
- **Mutation testing:** selected mutations replace the immediate subset with all previously committed targets, or derive it afresh from those targets at each cutover. The new regressions kill both.

The immediate-write regression failed against the prior implementation for the expected durable target count; the consecutive-cutover case killed the corresponding selected mutation. Focused checkpoint tests: 13 passed. Full-suite and mutation totals are recorded in the working-context checkpoint.
