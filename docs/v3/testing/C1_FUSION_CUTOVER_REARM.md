# C1 retained Fusion deadline rearm — 2026-10-24

Contract: planning `0ca57a3`, Layer 2 §2.5 and Layer 0 §3.1. The elapsed
job adapter now replaces an old-generation Fusion timer with a rebased
deadline without extending its monotonic due time. At or after the due time
it schedules a zero-delay recheck under the new generation. An
unrepresentable future deadline cancels the old job and clears pending state
while retaining the token counter. An empty state cancels any old job.
The callback carries the rebased deadline; the owner still checks the
generation/token before evaluation. The lifecycle owner has not yet wired
this adapter to the durable composed cutover.

## Five-method evidence

- **Decision table:** future dwell replaces old job; exact-due and overdue
  grace schedule immediately; unrepresentable future clears pending and old
  job; empty state cancels old job.
- **Boundary values:** remaining delay positive, zero and negative; a due
  instant near the supported calendar maximum; zero versus one retained arm.
- **MC/DC:** pending and grace cannot both be armed; either alone is
  accepted. The overdue `<=` boundary is independently observed at equality
  and after due. The representable/unrepresentable branch controls retention.
- **Property-based:** 20 shrinkable positive remaining delays verify the new
  timer cannot fire earlier than the remaining elapsed interval.
- **Mutation testing:** changing exact-due behavior, retaining an old job
  after unrepresentability and suppressing the rebased callback each failed
  focused tests. Probes disabled and purged bytecode.

Focused deadline/stability tests: 26 passed. Full V3 suite: 3,645 passed
with seed 3145 and no-deadline Hypothesis profile; two benign pytest rewrite
warnings. Ruff lint/format, mypy for 174 source files and diff check passed.
No live HA or composed-generation cutover test was run.
