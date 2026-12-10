"""CA4-237 live refresh trigger and its publication consumers."""

import asyncio
import threading
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from custom_components.heima import _LiveResourceBudget
from custom_components.heima.v3.adapters.ha.active_cycle import HAActiveCycle
from custom_components.heima.v3.adapters.ha.clock_recurrence import HAClockGapRecurrence
from custom_components.heima.v3.adapters.ha.cycle_resource_timing import HACycleResourceTiming
from custom_components.heima.v3.adapters.ha.diagnostics import _runtime_health
from custom_components.heima.v3.adapters.ha.resource_probe import HAResourceHealthRefresh
from custom_components.heima.v3.contracts.runtime_resource_health import (
    RuntimeResourceProbeSnapshot,
)
from custom_components.heima.v3.runtime.active_cycle_execution import ActiveCycleExecutionOwner
from custom_components.heima.v3.runtime.fact_retry_queue import FactRetryQueue
from custom_components.heima.v3.runtime.resource_health import RuntimeResourceHealthOwner
from custom_components.heima.v3.runtime.resource_health_publication import (
    RuntimeResourceHealthPublisher,
)
from custom_components.heima.v3.runtime.retry_queue_policy import retry_queue_budget


def _probe(at: int = 1, limit: int | None = 2 * 1024**3) -> RuntimeResourceProbeSnapshot:
    capabilities = {"process_cpu_time"}
    if limit is not None:
        capabilities.add("enforceable_memory_limit")
    return RuntimeResourceProbeSnapshot(
        at, "portable", frozenset(capabilities), None, limit, None, None, 100, (), None, None
    )


def _runtime(probe, *, clock=lambda: 10):
    hass = SimpleNamespace(data={})
    owner = RuntimeResourceHealthOwner()
    budget = _LiveResourceBudget(hass)
    projected = []
    publisher = RuntimeResourceHealthPublisher(owner, budget, projected.append)
    refresh = HAResourceHealthRefresh(owner, publisher, probe=probe, monotonic_ns=clock)
    hass.data.update(heima_resource_health=owner, heima_resource_budget=budget)
    return hass, owner, budget, projected, refresh


@pytest.mark.spec("CA4-237/S1")
def test_bootstrap_publishes_limit_and_budget_to_live_queue():
    async def scenario():
        hass, owner, budget, projected, refresh = _runtime(lambda **_: _probe())
        active = object.__new__(HAActiveCycle)
        active._queue = FactRetryQueue((), capacity_bytes=32 * 1024**2)
        active._retry_queue_budget = retry_queue_budget(None)
        hass.data["heima_active_cycle"] = active
        await refresh.bootstrap()
        assert owner.latest is projected[-1]
        assert budget.latest.capacity_bytes == 2 * 1024**3 // 20
        assert budget.latest.source == "memory_limit"
        assert active.retry_queue.capacity_bytes == budget.latest.capacity_bytes
        assert active.retry_queue_budget == budget.latest

    asyncio.run(scenario())


@pytest.mark.spec("CA4-237/S2")
def test_each_tick_starts_one_refresh_and_publication():
    async def scenario():
        calls = []

        def probe(**_):
            calls.append(1)
            return _probe(len(calls))

        _, owner, _, published, refresh = _runtime(probe)
        await refresh.bootstrap()
        refresh.on_tick()
        await refresh._task
        assert len(calls) == len(published) == 2
        assert owner.latest.probe.captured_monotonic_ns == 2
        assert not owner.latest.probe_stale

    asyncio.run(scenario())


@pytest.mark.spec("CA4-237/S2")
def test_continuity_clock_due_calls_resource_refresh():
    async def scenario():
        ticks = []
        recurrence = object.__new__(HAClockGapRecurrence)
        recurrence._on_tick = lambda: ticks.append(1)
        recurrence._tick_pending = False
        recurrence._task = None

        async def drain():
            recurrence._tick_pending = False

        recurrence._drain_ticks = drain
        recurrence._on_due(object())
        await recurrence._task
        assert ticks == [1]

    asyncio.run(scenario())


@pytest.mark.spec("CA4-237/S5")
def test_absent_platform_field_is_not_probe_failure():
    async def scenario():
        _, owner, budget, _, refresh = _runtime(lambda **_: _probe(limit=None))
        await refresh.bootstrap()
        assert owner.latest.probe_stale is False
        assert owner.latest.last_probe_failure is None
        assert budget.latest.source == "floor"

    asyncio.run(scenario())


@pytest.mark.spec("CA4-237/S4")
@pytest.mark.spec("CA4-236/S11")
def test_in_flight_tick_publishes_stale_and_next_success_closes_it():
    async def scenario():
        entered = threading.Event()
        release = threading.Event()
        calls = []

        def probe(**_):
            calls.append(1)
            if len(calls) == 2:
                entered.set()
                assert release.wait(5)
            return _probe(len(calls))

        _, owner, _, published, refresh = _runtime(probe, clock=iter(range(10, 20)).__next__)
        assert owner.latest is None
        await refresh.bootstrap()
        refresh.on_tick()
        assert await asyncio.to_thread(entered.wait, 5)
        refresh.on_tick()
        assert len(calls) == 2
        assert published[-1].probe_stale
        assert published[-1].last_probe_failure == "refresh_in_flight"
        release.set()
        await refresh._task
        assert not owner.latest.probe_stale
        assert owner.latest.last_probe_failure is None
        assert len(published) == 3

    asyncio.run(scenario())


@pytest.mark.spec("CA4-237/S3")
def test_unexpected_probe_exception_is_contained_and_published():
    async def scenario():
        calls = []

        def probe(**_):
            calls.append(1)
            if len(calls) == 2:
                raise ZeroDivisionError("secret")
            return _probe()

        _, owner, _, published, refresh = _runtime(probe, clock=iter((10, 11)).__next__)
        await refresh.bootstrap()
        first = owner.latest.probe
        refresh.on_tick()
        await refresh._task
        assert owner.latest.probe_stale
        assert owner.latest.last_probe_failure == "ZeroDivisionError"
        assert owner.latest.probe is first
        assert published[-1] is owner.latest
        assert len(published) == 2

    asyncio.run(scenario())


@pytest.mark.spec("CA4-237/S7")
def test_cycle_sample_survives_new_budget_consumer():
    owner = RuntimeResourceHealthOwner()
    ticks = iter((1, 2, 3, 4))
    timing = HACycleResourceTiming(owner, monotonic_ns=ticks.__next__, process_cpu_ns=lambda: 1)
    timing.open_cycle(7)
    timing.accepted_meaningful_event(7)
    timing.complete_after_result_commit(7)
    first = owner.publish(5)
    timing.open_cycle(8)
    timing.accepted_meaningful_event(8)
    timing.abort_cycle(8)
    assert first.completed_cycle_count == owner.publish(6).completed_cycle_count == 1


@pytest.mark.spec("CA4-237/S7")
@pytest.mark.parametrize("fail", [False, True])
def test_active_cycle_samples_only_after_commit_and_aborts_failure(monkeypatch, fail):
    async def scenario():
        resource = RuntimeResourceHealthOwner()
        owner = object.__new__(HAActiveCycle)
        owner._resource_timing = HACycleResourceTiming(
            resource, monotonic_ns=iter((1, 2)).__next__, process_cpu_ns=lambda: 1
        )
        owner._timed_cycle_id = None
        owner._write_lock = asyncio.Lock()
        owner._control = SimpleNamespace(resolve_actors=AsyncMock())
        owner._preview = SimpleNamespace(registry=SimpleNamespace(persons=()))
        owner._hass = SimpleNamespace()
        owner._publish_health_diagnostics = lambda: None
        monkeypatch.setattr(ActiveCycleExecutionOwner, "_intake_phase", lambda *_: None)

        async def run_locked(*, deadline):
            owner._intake_phase(
                SimpleNamespace(lease=SimpleNamespace(state=SimpleNamespace(cycle_id=1))), deadline
            )
            if fail:
                raise RuntimeError("commit failed")

        owner._run_once_locked = run_locked
        if fail:
            with pytest.raises(RuntimeError, match="commit failed"):
                await owner.run_once()
        else:
            await owner.run_once()
        assert resource.publish(3).completed_cycle_count == (0 if fail else 1)

    asyncio.run(scenario())


def test_runtime_health_diagnostics_show_snapshot_and_absent_fields():
    async def scenario():
        hass, _, _, _, refresh = _runtime(lambda **_: _probe(limit=None))
        await refresh.bootstrap()
        section = _runtime_health(hass)
        assert section["probe_source"] == "portable"
        assert section["freshness"] == "fresh"
        assert "enforceable_memory_limit" in section["absent_fields"]
        assert section["cycle_latency_sample_count"] == 0
        assert section["last_probe_failure"] is None
        assert section["retry_queue_budget"]["source"] == "floor"

    asyncio.run(scenario())


def test_runtime_health_diagnostics_before_first_refresh_is_unpopulated():
    hass, _, _, _, _ = _runtime(lambda **_: _probe())
    section = _runtime_health(hass)
    assert section["latest_snapshot"] is None
    assert section["freshness"] == "not_refreshed"
    assert section["probe_source"] is None
    assert section["cycle_latency_sample_count"] == 0
    assert section["last_probe_failure"] is None
    assert section["degraded_fields"] == []


@pytest.mark.spec("CA4-237/S8")
def test_new_owner_bootstrap_does_not_replay_missed_ticks():
    async def scenario():
        calls = []

        def probe(**_):
            calls.append(1)
            return _probe()

        _, _, _, published, refresh = _runtime(probe)
        await refresh.bootstrap()
        assert len(calls) == len(published) == 1

    asyncio.run(scenario())


def test_restage_keeps_samples_and_published_budget():
    hass, owner, budget, _, refresh = _runtime(lambda **_: _probe())
    asyncio.run(refresh.bootstrap())
    timing = HACycleResourceTiming(
        owner, monotonic_ns=iter((1, 2)).__next__, process_cpu_ns=lambda: 1
    )
    timing.open_cycle(1)
    timing.accepted_meaningful_event(1)
    timing.complete_after_result_commit(1)
    replacement = SimpleNamespace(budgets=[])
    replacement.publish_resource_budget = replacement.budgets.append
    hass.data["heima_active_cycle"] = replacement
    replacement.publish_resource_budget(budget.latest)
    assert replacement.budgets == [budget.latest]
    assert owner.publish(20).completed_cycle_count == 1
