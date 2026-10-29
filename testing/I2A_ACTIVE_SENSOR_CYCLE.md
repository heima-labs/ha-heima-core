# I2a — active Sensor cycle

The I1 active generation now owns a production Sensor intake. The HA state
listener watches only staged entity ids and schedules serialized cycles on the
HA loop. Each cycle uses the shared floor-seeded clock, pinned staged Sensor
bindings and source registrations, one HA read per Sensor, Layer-0 write-on-change
admission, in-memory forwarding, and one matched SQLite batch/marker receipt.
The active-pointer callback is transferred to the HA loop because HA delivered
restart restaging from `SyncWorker_0` in the isolated lab. A read, clock-gap,
or writer failure blocks this owner; it does not close the process interruption.
I2d will connect complete continuity, retry and overflow ownership.

Focused behavior: initial motion read persisted `False`; an unchanged read
produced no additional fact; a changed read persisted `True`. The listener
tracked only `binary_sensor.motion`, and shutdown unsubscribed it. Tests also
cover the HA-loop handoff, read failure, clock-gap refusal, writer-wait
cancellation/settlement, closed-owner refusal, and diagnostic forwarding.

Isolated HA V3 smoke, port 18823: restarted only the
`heima-v3-lab-homeassistant-1` container after the loop handoff fix. Startup
logs had no new Heima errors. The existing I1 manifest produced one durable
`occupancy.evidence.motion.lab_motion=False` fact at
`2026-10-29T14:21:05.099035+00:00`, with `kind=sensor`,
`source_id=lab_motion`, `source_type=None`, and a cycle commit marker. The
process interruption remained open, as required until I2d's complete proof.
No lab credentials or tokens were used.

Verification: focused active-cycle tests 7 passed; full V3 suite
4,505 passed after the I2a regressions; mypy 280 source files passed; Ruff
check and format on changed files passed. The repository-wide Ruff check
still finds 118 pre-existing issues in untouched V3 files, so the focused
check is the relevant gate here.

Mutation evidence (C-05): `mutmut run --max-children 2`, scoped to
`HAActiveSensorCycle._current_inventory`, `_observe_clock`, `_finish_clock`,
and `run_once`: 116 generated/tested, 97 killed, 16 message-only survivors,
3 other survivors resolved as equivalent. Two alter only the opaque
correlation-id prefix while preserving a fresh unique id; one changes the
diagnostic logger formatting but retains the diagnostic code in the log.
Regression tests killed the non-equivalent closed-owner, clock-gap,
correlation-id removal, read-failure, writer-cancellation, and diagnostic-loss
mutants. New listener wiring and the `SensorAdmissionResult` handoff are
plumbing under P-14; mutmut is exempt there.

Test-only-reachable modules (`scripts/v3_code_economy.py`): 115 → 92.
