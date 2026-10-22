# A4 CA4-151 compliance review — 2026-10-22

Implementation `1e39b33` on `feat/v3-implementation` and authoritative
planning `718d16b` on `feat/v3-planning` were clean at review start. Read
Layer 0 §§3.1/7.1–7.4/9/10/13, Layer 2 §2.5/§3/§6, the CA4-151 review,
registry, workflow and the implementation's A4 handoff. This is a scope
audit, not a declaration that full A4 or C1 works in HA.

| Contract | Current evidence | Remaining boundary |
|---|---|---|
| Layer 2 declares members; Layer 0 receives a frozen set | Sensor role staging; typed generation/fingerprint set and exact checkpoint membership | Full Actuator/Sensor set producer and composition commit are C1 |
| Startup, degraded and settling thresholds | Pure O(1) rule; incremental fresh-read counters; 10/5, 3/2, 1/1, empty, 60 s and 120 s tests | Full episode-state composition and active-generation cutover |
| Power evidence | Declared Sensor path and fallback denominator; first-read comparison from matched durable baseline; silent baselined member counted unavailable | The off→on evidence producer and episode-id lifecycle; simultaneous power/degraded precedence requires developer decision |
| Entity labels | Conservative pure rule for an established difference | Layer-2 known reset behavior and per-member diagnostic projection |
| Checkpoint observations | `v2` exact member schema; bounded projection, omission, generation fence, matched retry and clock floor | Target/confirmation partitions and complete atomic checkpoint owner |
| Checkpoint cadence | One 60-second `IntervalRecurrence` boundary, clean no-I/O and real SQLite retry tests | Install after full owner; immediate confirmation and return-to-normal triggers |
| Runtime health §9 and Recovery diagnostics §10 | Prior A4 clock/stop diagnostics exist separately | `RuntimeHealthSnapshot`, resource probe, recovery diagnostic projection and Layer-8 handoff |

No unreviewed product rule was added for simultaneous `power_recovery` and
`degraded_recovery`. The Layer 0 table admits both after startup without an
explicit precedence. Developer feedback was requested. The next dependent
block is the state owner that latches an episode, mints one stable ID and
freezes a cycle view; the complete checkpoint and health slices can proceed
independently. Layer-5/6 confirmation and real HA producer inputs remain
downstream dependencies, so current A4 is **not complete**.

Update 2026-10-22: planning `0ca57a3`/CA4-152 resolves this historical
precedence question. The episode/state owner is now verified in
`A4_RECOVERY_EPISODE.md`. Cycle-barrier freezing and full A4 composition
remain open.

The last code gate after `1e39b33` was 3,175 V3 tests passed with seed 3145,
three selected cadence mutants killed, mypy 119 sources, Ruff and diff
checks passed. This documentation audit did not rerun runtime tests. No
push, merge or deployment occurred.
