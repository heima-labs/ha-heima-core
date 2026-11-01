"""A4 barrier freezes durable baselines and checkpoints normal transitions."""

import sqlite3

import pytest

from custom_components.heima.v3.adapters.ha.recovery_checkpoint_recurrence import (
    HARecoveryCheckpointRecurrence,
)
from custom_components.heima.v3.adapters.ha.recovery_cycle import HARecoveryCycle
from custom_components.heima.v3.contracts.cycle_barrier import CycleInputBarrier
from custom_components.heima.v3.contracts.recovery_observations import (
    RecoveryObservationMember,
    build_recovery_observation_set,
)
from custom_components.heima.v3.runtime.clock import CycleClock
from custom_components.heima.v3.runtime.interval_recurrences import IntervalRecurrences
from custom_components.heima.v3.runtime.recovery_cycle_owner import RecoveryCycleOwner
from custom_components.heima.v3.runtime.timing import AtJobScheduler
from custom_components.heima.v3.runtime.timing_clock import TimingClock
from custom_components.heima.v3.storage.recovery_checkpoint_owner import RecoveryCheckpointOwner
from custom_components.heima.v3.storage.sqlite_recovery_checkpoint import (
    prepare_critical_checkpoint_entries,
)
from tests.v3.adapters.ha.test_recovery_checkpoint_recurrence import Source, Timer
from tests.v3.runtime.test_recovery_cycle_owner import START, at
from tests.v3.storage.test_recovery_checkpoint_owner import prepared_host
from tests.v3.storage.test_sqlite_recovery_targets import target


@pytest.mark.asyncio
async def test_normal_barrier_exposes_only_prior_durable_target_and_writes_immediately(tmp_path):
    path = tmp_path / "checkpoint.db"
    host = await prepared_host(path)
    power = RecoveryObservationMember("sensor.power", "power_evidence")
    channel = RecoveryObservationMember("light.a/main", "actuator_channel")
    observation_set = build_recovery_observation_set("generation", (power, channel))
    checkpoint = RecoveryCheckpointOwner(host, observation_set)
    checkpoint.stage(prepare_critical_checkpoint_entries(observation_set, {}))
    checkpoint.stage_targets((target("true"),))
    async with host.exclusive():
        initial = checkpoint.dispatch_tick(START)
        assert initial is not None
        checkpoint.settle(initial, await host.wait(initial))
    cycle = RecoveryCycleOwner(observation_set, None, START, run_id="run-a")
    source = Source()
    timer = Timer()
    scheduler = AtJobScheduler(timer)
    clock = TimingClock(CycleClock(), source, scheduler, lambda _: None, lambda _: None)
    clock.next_cycle()
    recurrence = IntervalRecurrences(scheduler, clock.read_execution, lambda _: None)
    cadence = HARecoveryCheckpointRecurrence(recurrence, clock, checkpoint, host, lambda _: None)
    assert cadence.start() is None
    wrong_checkpoint = RecoveryCheckpointOwner(host, observation_set)
    wrong_cadence = HARecoveryCheckpointRecurrence(
        recurrence, clock, wrong_checkpoint, host, lambda _: None
    )
    with pytest.raises(ValueError, match="different checkpoint owner"):
        HARecoveryCycle(cycle, checkpoint, wrong_cadence)
    boundary = HARecoveryCycle(cycle, checkpoint, cadence)
    try:
        checkpoint.stage_targets((target("false"),))
        cycle.read_fresh(power, True, {"state": True}, at(1), power_off_to_on_during_downtime=True)
        cycle.read_fresh(channel, True, {"state": "on"}, at(1))
        first = await boundary.capture_after_intake(CycleInputBarrier(1, at(1), 0), {})
        assert first.state == "power_recovery" and first.baselines == ()
        second = await boundary.capture_after_intake(CycleInputBarrier(2, at(2), 0), {})
        assert second.state == "recovery_settling" and second.baselines == ()
        normal = await boundary.capture_after_intake(CycleInputBarrier(3, at(122), 0), {})
        assert normal.state == "normal" and normal.baselines == (target("true"),)
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT completed_at FROM recovery_checkpoint_v2 WHERE slot = 1"
            ).fetchone() == (at(122),)
        assert checkpoint.eligible_durable_targets == (target("true"),)
        assert checkpoint.dirty
        with pytest.raises(RuntimeError, match="latest cycle view"):
            boundary.complete_reconciliation(first)
        assert boundary.complete_reconciliation(normal)
        assert not boundary.complete_reconciliation(normal)
        async with host.exclusive():
            periodic = checkpoint.dispatch_tick(at(123))
            assert periodic is not None
            checkpoint.settle(periodic, await host.wait(periodic))
        assert checkpoint.eligible_durable_targets == (target("false"),)
    finally:
        await cadence.aclose()
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("changed_owner", ("cycle", "checkpoint", "both"))
async def test_generation_cutover_rejects_unreconciled_prior_cycle_view(tmp_path, changed_owner):
    host = await prepared_host(tmp_path / "checkpoint.db")
    power = RecoveryObservationMember("sensor.power", "power_evidence")
    old_set = build_recovery_observation_set("old", (power,))
    checkpoint = RecoveryCheckpointOwner(host, old_set)
    cycle = RecoveryCycleOwner(old_set, None, START, run_id="run-a")
    source = Source()
    timer = Timer()
    scheduler = AtJobScheduler(timer)
    clock = TimingClock(CycleClock(), source, scheduler, lambda _: None, lambda _: None)
    clock.next_cycle()
    recurrence = IntervalRecurrences(scheduler, clock.read_execution, lambda _: None)
    cadence = HARecoveryCheckpointRecurrence(recurrence, clock, checkpoint, host, lambda _: None)
    boundary = HARecoveryCycle(cycle, checkpoint, cadence)
    try:
        cycle.read_fresh(power, True, {"state": True}, at(1), power_off_to_on_during_downtime=True)
        await boundary.capture_after_intake(CycleInputBarrier(1, at(1), 0), {})
        await boundary.capture_after_intake(CycleInputBarrier(2, at(2), 0), {})
        normal = await boundary.capture_after_intake(CycleInputBarrier(3, at(122), 0), {})
        assert normal.state == "normal" and normal.recovery_episode_id is not None
        new_set = build_recovery_observation_set("new", (power,))
        if changed_owner in ("checkpoint", "both"):
            checkpoint.replace_observation_set(prepare_critical_checkpoint_entries(new_set, {}), {})
        if changed_owner in ("cycle", "both"):
            cycle.replace_observation_set(new_set, None)
        with pytest.raises(RuntimeError, match="generation changed"):
            boundary.complete_reconciliation(normal)
    finally:
        await cadence.aclose()
        await host.aclose()
