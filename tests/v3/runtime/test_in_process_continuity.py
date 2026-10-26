"""In-process continuity boundary and pending-settlement decisions."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_barrier import CycleInputBarrier
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.history_view_requirement_staging import EventBufferStream
from custom_components.heima.v3.runtime.in_process_continuity import InProcessContinuity

START = datetime(2026, 10, 26, tzinfo=UTC)
STREAM = EventBufferStream("actuator.manual_control", Location("room", room_id="kitchen"))


def at(seconds: int) -> str:
    return format_instant(START + timedelta(seconds=seconds))


def barrier(seconds: int) -> CycleInputBarrier:
    return CycleInputBarrier(4, at(seconds), 0)


def test_no_fresh_intake_cannot_certify_empty_gap_inventory():
    owner = InProcessContinuity((STREAM,))
    before = owner.snapshot(barrier(10), (STREAM,))
    assert before.observing_since == at(10)
    assert before.process_metadata_trustworthy is False
    assert before.stream_metadata_trustworthy[STREAM] is True
    owner.establish_intake(barrier(10))
    after = owner.snapshot(barrier(10), (STREAM,))
    assert after.process_metadata_trustworthy is True
    with pytest.raises(RuntimeError, match="already established"):
        owner.establish_intake(barrier(11))


def test_open_and_pending_closed_process_gap_remain_untrusted_until_acknowledged():
    owner = InProcessContinuity((STREAM,))
    owner.establish_intake(barrier(0))
    owner.open_gap("clock-1", at(5), "clock_discontinuity")
    open_view = owner.snapshot(barrier(10), (STREAM,))
    assert open_view.process_gaps[0].interval.end == at(10)
    assert open_view.process_gaps[0].interval.include_end is True
    assert open_view.process_metadata_trustworthy is False
    with pytest.raises(RuntimeError, match="open gap"):
        owner.acknowledge("clock-1")
    owner.close_gap("clock-1", at(12))
    pending = owner.snapshot(barrier(20), (STREAM,))
    assert pending.process_gaps[0].interval.end == at(12)
    assert pending.process_gaps[0].interval.include_end is False
    assert pending.process_metadata_trustworthy is False
    owner.acknowledge("clock-1")
    settled = owner.snapshot(barrier(20), (STREAM,))
    assert settled.process_metadata_trustworthy is True
    assert settled.process_gaps == pending.process_gaps


def test_stream_gap_does_not_degrade_unrelated_scope():
    other = EventBufferStream("actuator.manual_control", Location("room", room_id="office"))
    owner = InProcessContinuity((STREAM, other))
    owner.establish_intake(barrier(0))
    owner.open_gap("source-1", at(5), "required_stream_unavailable", stream=STREAM)
    snapshot = owner.snapshot(barrier(10), (STREAM, other))
    assert snapshot.process_metadata_trustworthy is True
    assert snapshot.stream_metadata_trustworthy == {STREAM: False, other: True}
    assert len(snapshot.stream_gaps[STREAM]) == 1
    assert snapshot.stream_gaps[other] == ()
    with pytest.raises(ValueError, match="registered"):
        owner.snapshot(
            barrier(10),
            (EventBufferStream("actuator.manual_control", Location("room", room_id="hall")),),
        )


def test_unknown_metadata_stays_unknown_after_gap_acknowledgement():
    owner = InProcessContinuity((STREAM,))
    owner.establish_intake(barrier(0))
    owner.invalidate_metadata(stream=STREAM)
    owner.open_gap("x", at(1), "queue_overflow", stream=STREAM)
    owner.close_gap("x", at(2))
    owner.acknowledge("x")
    assert owner.snapshot(barrier(3), (STREAM,)).stream_metadata_trustworthy[STREAM] is False


def test_process_metadata_invalidation_blocks_clean_intake_without_a_gap():
    owner = InProcessContinuity((STREAM,))
    owner.establish_intake(barrier(0))
    assert owner.snapshot(barrier(1), (STREAM,)).process_metadata_trustworthy is True
    owner.invalidate_metadata()
    assert owner.snapshot(barrier(1), (STREAM,)).process_metadata_trustworthy is False


def test_future_opening_is_not_published_early_and_snapshot_rejects_pre_intake_barrier():
    owner = InProcessContinuity((STREAM,))
    owner.establish_intake(barrier(5))
    owner.open_gap("future", at(20), "queue_overflow")
    assert owner.snapshot(barrier(10), (STREAM,)).process_gaps == ()
    with pytest.raises(ValueError, match="precedes fresh intake"):
        owner.snapshot(barrier(4), (STREAM,))


def test_closed_later_gap_is_active_at_earlier_snapshot_barrier():
    owner = InProcessContinuity((STREAM,))
    owner.establish_intake(barrier(0))
    owner.open_gap("x", at(5), "clock_discontinuity")
    owner.close_gap("x", at(10))
    owner.acknowledge("x")
    snapshot = owner.snapshot(barrier(5), (STREAM,))
    assert snapshot.process_gaps[0].interval.start == at(5)
    assert snapshot.process_gaps[0].interval.end == at(5)
    assert snapshot.process_gaps[0].interval.include_end is True


def test_duplicate_boundary_and_backward_close_are_rejected_without_changing_gap():
    owner = InProcessContinuity((STREAM,))
    owner.establish_intake(barrier(0))
    owner.open_gap("x", at(5), "process_interruption")
    with pytest.raises(ValueError, match="already used"):
        owner.open_gap("x", at(6), "process_interruption")
    with pytest.raises(ValueError, match="precedes start"):
        owner.close_gap("x", at(4))
    assert owner.snapshot(barrier(7), (STREAM,)).process_gaps[0].interval.end == at(7)


@settings(max_examples=50, deadline=None)
@given(st.integers(min_value=0, max_value=1000), st.integers(min_value=0, max_value=1000))
def test_generated_pending_gap_never_proves_trust(start: int, duration: int):
    owner = InProcessContinuity((STREAM,))
    owner.establish_intake(barrier(0))
    owner.open_gap("x", at(start), "clock_discontinuity")
    owner.close_gap("x", at(start + duration))
    snapshot = owner.snapshot(barrier(start + duration), (STREAM,))
    assert snapshot.process_metadata_trustworthy is False
    owner.acknowledge("x")
    assert owner.snapshot(barrier(start + duration), (STREAM,)).process_metadata_trustworthy
