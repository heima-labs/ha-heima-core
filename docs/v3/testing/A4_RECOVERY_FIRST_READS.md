# A4 first-read checkpoint comparison — 2026-10-22

Planning `718d16b`, Layer 0 §§7.1/7.3/13, Layer 1 persisted projection and
CA4-151. This process-start owner reads only a checkpoint matched to the
active `RecoveryObservationSet`. It records which members have a usable
baseline and which are unavailable or canonically different at their first
fresh read. Later reads cannot rewrite first-read evidence. Current
projections are validated and discarded after comparison; absent or invalid
current projections remain unknown rather than falsely proving sameness or
difference. The power-pattern rule consumes these two immutable sets.

Decision table: same available first read → no affected flag; different
available → affected; unavailable with baseline → affected; no baseline,
changed generation or invalid current projection → no pattern evidence;
subsequent reads → no change. Boundaries include zero baselines, a missing
fourth member and a real SQLite close/reopen. Independent tests exercise
baseline presence, availability and value equality. Hypothesis generates
later values and proves the first-read fence. Three mutations were killed:
rewrite first read, ignore unavailable, and invert equality.

Focused tests: 5 passed. Full V3 suite: 3,161 passed with
`PYTHONHASHSEED=3145`; mypy passed 117 sources, Ruff lint/format and
`git diff --check` passed. This is local SQLite evidence, not live HA
evidence. The producer that supplies normalized current projections and the
episode owner remain A4/C1 integration work.
