# I2c — Fusion in the active HA cycle

The active generation now binds staged Sensor and Fusion producer ports to one
`FusionCycleOwner`. Sensor and Actuator intake completes before the input
barrier; the frozen Fusion DAG then evaluates in that cycle and forwards its
state transitions into the same durable batch. The generation's declared
previous-cycle self-memory keys are passed to the Layer-0/1 runner.

The active cycle owns the elapsed `AtJobScheduler` and queues Fusion deadline
callbacks on its serialized drain loop. A callback opens a targeted cycle,
recomputes from current in-memory state, and writes a changed derived fact
without reading HA. Closing the active cycle cancels its pending jobs.

A production-entry test stages a nonempty Direct Fusion candidate over the
I1 motion Sensor, commits it to the runtime, and verifies the initial and
changed motion facts precede their derived facts in each durable cycle. A
second test uses a short positive dwell and verifies the elapsed callback
writes in a later cycle without another HA read. The I1 laboratory manifest
has no Fusion rule, so these focused tests supply the nonempty candidate;
the laboratory's empty Fusion DAG remains valid.

Verification: 4,511 V3 tests passed with `pytest -o asyncio_mode=auto`;
Ruff check/format on changed files and mypy on 279 source files passed.
Test-only-reachable modules (`scripts/v3_code_economy.py`): 84 → 73.
