# A4 recovery confirmation lifecycle — 2026-10-22

The later `A4_IMMEDIATE_RECOVERY_CHECKPOINT.md` composes this partition with
the current critical-observation snapshot in one immediate transaction.

Planning `0ca57a3`, Layer 0 §§5.1.3/7.3/7.4.1/13 and Layer 5 §6.0.
Layer 0 owns one process-local request per episode/channel and requires an
identical fresh Layer-5 proposal to retain its id and deadline. A changed
proposal, generation, terminal outcome or expiry closes it before another
can open. `begin_response` accepts only the verified response boundary,
checks current-run id, monotonic deadline, current fingerprint and generation,
and applies the two-hour non-resident-admin last-resort rule. Approval returns
a dispatch token only after the exact transition's SQLite commit settles.

The request owner prepares one immutable transition at a time. A separate
SQLite partition keeps its bounded audit envelope, strict canonical read,
terminal compare-and-swap and replay-safe idempotence. The shared writer host
settles the immediate request write; a failed or uncertain write keeps the
exact pending transition and publishes neither occurrence nor dispatch token.
On restart old ids are never ingress-authorized; each prior open must receive
its invalidated terminal checkpoint before a replacement opens. The occurrence
uses one stable operation id per phase for downstream Layer 6/8 consumers.

Decision table: identical proposal reuses; changed proposal closes; satisfied
cancels; inadmissible invalidates; expiry closes; fresh matching resident
approval dispatches only after commit; guest cannot answer; non-resident admin
waits while a resident endpoint exists, then can answer at two hours or
immediately when none exists. A second response and a pre-restart id have no
effect. Boundary tests cover one second below and exactly at the 2-hour and
24-hour transitions, and exact SQL replay versus changed replay. MC/DC cases
vary response fingerprint, generation, current-run membership, actor role,
admin bit and resident endpoint. Hypothesis samples the entire pre-escalation
second range and proves an admin cannot answer while the resident endpoint
exists. Four selected mutations were killed: exact deadline acceptance,
ignored resident endpoint, changed-content SQL replay, and publication after
failed checkpoint (`tests/v3/mutation_recovery_confirmation.py`).

Focused confirmation and startup tests: 49 passed before the final expiry and
audit refinements; full V3 suite after them: 3,238 passed. Mypy passed 126
sources. Ruff V3 lint and `git diff --check` passed. The confirmation partition
currently writes separately from the current critical-entity projection, so
the combined §7.3 immediate snapshot path remains to be composed. The Layer-5
proposal producer, common authenticated ingress, Layer-6 outbox consumer,
active cycle and HA lifecycle wiring also remain outside this block. This is
not a claim that all A4 acceptance criteria are satisfied.
