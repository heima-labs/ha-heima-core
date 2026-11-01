"""Clock correction intents reach hot-history continuity before SQL settlement."""

from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_barrier import CycleInputBarrier
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.clock import CycleClock
from custom_components.heima.v3.runtime.clock_gap_continuity import ClockGapContinuityBridge
from custom_components.heima.v3.runtime.event_buffer import EventOccurrenceBuffer
from custom_components.heima.v3.runtime.history_window_coverage import certify_history_windows
from custom_components.heima.v3.runtime.in_process_continuity import InProcessContinuity
from custom_components.heima.v3.runtime.intake_evidence import HAIntakeCollector
from custom_components.heima.v3.runtime.state_buffer import StateTransitionBuffer
from custom_components.heima.v3.storage.accounting_inventory import AccountingInventory
from custom_components.heima.v3.storage.clock_gap_owner import ClockGapOwner
from tests.v3.runtime.test_cycle_runner_history import EVENT, declarations
from tests.v3.storage.test_clock_gap_owner import T0, T10, T11, T20, host


def continuity(*streams):
    owner = InProcessContinuity(streams, generation_id="active")
    collector = HAIntakeCollector(cycle_id=1, generation_id="active", staged_binding_ids=())
    owner.establish_intake(collector.seal(CycleInputBarrier(1, T0, 0), source_health_valid=True))
    return owner


def gap_owner(tmp_path):
    worker = host(tmp_path / "clock.db")
    owner = ClockGapOwner("run", AccountingInventory(), worker)
    clock = CycleClock()
    clock.next_cycle(T0, 0)
    tick = clock.next_cycle(T10, 1_000_000_000)
    owner.observe(tick.comparison)
    return owner, worker


@pytest.mark.asyncio
async def test_pending_opening_and_closing_remain_untrusted_until_both_receipts(tmp_path):
    gaps, worker = gap_owner(tmp_path)
    owner = continuity(EVENT)
    bridge = ClockGapContinuityBridge(gaps, owner)
    try:
        bridge.sync()
        initial = owner.snapshot(CycleInputBarrier(2, T11, 0), ())
        assert len(initial.process_gaps) == 1
        assert initial.process_gaps[0].interval.start == T0
        assert initial.process_gaps[0].interval.end == T10
        assert not initial.process_metadata_trustworthy

        async with worker.exclusive():
            first = gaps.dispatch()
            assert first is not None
            gaps.settle(first, await worker.wait(first))
        bridge.sync()
        assert not owner.snapshot(CycleInputBarrier(2, T20, 0), ()).process_metadata_trustworthy
        pending_coverage = certify_history_windows(
            CycleInputBarrier(2, T20, 0),
            declarations(),
            owner.snapshot(CycleInputBarrier(2, T20, 0), (EVENT,)),
            state_buffer=StateTransitionBuffer({}),
            event_buffer=EventOccurrenceBuffer({EVENT: Window(900)}),
        )
        assert pending_coverage["events"].observation_coverage.status == "incomplete"

        async with worker.exclusive():
            second = gaps.dispatch()
            assert second is not None
            gaps.settle(second, await worker.wait(second))
        bridge.sync()
        settled = owner.snapshot(CycleInputBarrier(2, T20, 0), ())
        assert settled.process_metadata_trustworthy
        assert len(settled.process_gaps) == 1
        coverage = certify_history_windows(
            CycleInputBarrier(2, T20, 0),
            declarations(),
            owner.snapshot(CycleInputBarrier(2, T20, 0), (EVENT,)),
            state_buffer=StateTransitionBuffer({}),
            event_buffer=EventOccurrenceBuffer({EVENT: Window(900)}),
        )
        assert coverage["events"].observation_coverage.status == "complete"
        bridge.sync()
        assert owner.snapshot(CycleInputBarrier(2, T20, 0), ()) == settled
    finally:
        await worker.aclose()


@pytest.mark.asyncio
async def test_periodic_open_gap_closes_only_on_next_cycle_and_matched_sql(tmp_path):
    worker = host(tmp_path / "clock.db")
    gaps = ClockGapOwner("run", AccountingInventory(), worker)
    clock = CycleClock()
    clock.next_cycle(T0, 0)
    gaps.observe(clock.compare(T10, 1_000_000_000))
    owner = continuity()
    bridge = ClockGapContinuityBridge(gaps, owner)
    try:
        bridge.sync()
        assert owner.snapshot(CycleInputBarrier(2, T11, 0), ()).process_gaps[0].interval.end == T11
        tick = clock.next_cycle(T11, 2_000_000_000)
        gaps.finish_at_cycle(tick)
        bridge.sync()
        pending = owner.snapshot(CycleInputBarrier(2, T20, 0), ())
        assert pending.process_gaps[0].interval.end == T11
        assert not pending.process_metadata_trustworthy
        while True:
            async with worker.exclusive():
                attempt = gaps.dispatch()
                if attempt is None:
                    break
                gaps.settle(attempt, await worker.wait(attempt))
            bridge.sync()
        assert owner.snapshot(CycleInputBarrier(2, T20, 0), ()).process_metadata_trustworthy
    finally:
        await worker.aclose()


@pytest.mark.asyncio
@settings(max_examples=8, deadline=None)
@given(st.integers(min_value=1, max_value=5))
async def test_property_independent_same_boundaries_keep_independent_gaps(count):
    with TemporaryDirectory() as directory:
        gaps, worker = gap_owner(Path(directory))
        owner = continuity()
        bridge = ClockGapContinuityBridge(gaps, owner)
        clock = CycleClock()
        clock.next_cycle(T0, 0)
        tick = clock.next_cycle(T10, 1_000_000_000)
        try:
            for _ in range(count - 1):
                gaps.observe(tick.comparison)
            bridge.sync()
            snapshot = owner.snapshot(CycleInputBarrier(2, T11, 0), ())
            assert len(snapshot.process_gaps) == count
            assert not snapshot.process_metadata_trustworthy
        finally:
            await worker.aclose()
