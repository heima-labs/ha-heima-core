"""A real cycle marker supplies canonical queue bytes and an ordered boundary."""

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_commit import CycleCommitMarker
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.runtime.overflow_admission import (
    OverflowEntry,
    overflow_cycle_marker_entry,
    plan_overflow_admission,
)
from custom_components.heima.v3.runtime.pending_cycle_marker import (
    PreparedPendingCycleMarker,
    prepare_pending_cycle_marker,
)
from custom_components.heima.v3.runtime.queue_loss import (
    GLOBAL_LOSS_RESERVE_BYTES,
    StreamQueueLoss,
)
from custom_components.heima.v3.runtime.retry_queue_policy import RetryEvictionCandidate
from custom_components.heima.v3.runtime.state_acceptance import (
    AppendOrder,
    StateAcceptanceCoordinator,
)
from custom_components.heima.v3.runtime.state_producers import PreparedStateProducerGeneration


def at(seconds: int):
    return format_instant(datetime(2026, 10, 20, tzinfo=UTC) + timedelta(seconds=seconds))


def completed(cycle_id: int, append_count: int):
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(
        lambda: generation, lambda _: None, last_cycle_id=cycle_id - 1
    )
    cycle = coordinator.begin_cycle(at(cycle_id), "marker")
    coordinator.capture_input_barrier(cycle)
    for _ in range(append_count):
        coordinator.allocate_order(cycle)
    return coordinator.complete_cycle(cycle)


@given(st.integers(min_value=0, max_value=20))
def test_real_cycle_marker_has_canonical_bytes_and_internal_end_position(append_count):
    boundary = completed(3, append_count)
    marker = CycleCommitMarker(3, at(4))
    pending = prepare_pending_cycle_marker(boundary, marker)
    entry = overflow_cycle_marker_entry(pending)
    assert pending.encoded == marker.projection().canonical_bytes
    assert pending.byte_size == len(pending.encoded)
    assert entry.byte_size == pending.byte_size
    assert entry.candidate.order == AppendOrder(3, append_count + 1)
    assert entry.candidate.kind == "boundary"
    assert entry.loss_start == at(3)
    assert entry.when == at(3)
    assert entry.loss_through == at(4)
    assert entry.stream_ref is None
    with pytest.raises(FrozenInstanceError):
        pending.encoded = b"changed"


@pytest.mark.parametrize("offset,retained", [(-1, False), (0, True), (1, True)])
def test_real_marker_boundary_capacity_is_exact(offset, retained):
    pending = prepare_pending_cycle_marker(completed(1, 0), CycleCommitMarker(1, at(2)))
    entry = overflow_cycle_marker_entry(pending)
    result = plan_overflow_admission(
        (), entry, capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + pending.byte_size + offset
    )
    assert (entry.candidate.order in result.retained) is retained
    assert (result.global_loss is None) is retained
    assert result.accounted_bytes <= GLOBAL_LOSS_RESERVE_BYTES + pending.byte_size + offset


def test_marker_rejects_foreign_cycle_and_early_completion():
    with pytest.raises(TypeError, match="prepare_pending_cycle_marker"):
        PreparedPendingCycleMarker()
    boundary = completed(3, 1)
    with pytest.raises(ValueError, match="another cycle"):
        prepare_pending_cycle_marker(boundary, CycleCommitMarker(4, at(4)))
    with pytest.raises(ValueError, match="precede"):
        prepare_pending_cycle_marker(boundary, CycleCommitMarker(3, at(2)))


def test_real_boundary_survives_ordinary_event_loss():
    pending = prepare_pending_cycle_marker(completed(1, 0), CycleCommitMarker(1, at(2)))
    boundary = overflow_cycle_marker_entry(pending)
    incoming = OverflowEntry(
        RetryEvictionCandidate(AppendOrder(2, 1), "event"),
        at(3),
        500,
        "event.ref",
        at(3),
    )
    loss = StreamQueueLoss("event.ref", at(3), at(3))
    capacity = (
        GLOBAL_LOSS_RESERVE_BYTES + pending.byte_size + len(loss.projection().canonical_bytes)
    )
    result = plan_overflow_admission((boundary,), incoming, capacity_bytes=capacity)
    assert result.retained == (boundary.candidate.order,)
    assert result.discarded == (incoming.candidate.order,)
    assert result.stream_losses == (loss,)
    assert result.global_loss is None


def test_real_boundaries_are_individual_global_fifo_items():
    first = overflow_cycle_marker_entry(
        prepare_pending_cycle_marker(completed(1, 0), CycleCommitMarker(1, at(2)))
    )
    second = overflow_cycle_marker_entry(
        prepare_pending_cycle_marker(completed(2, 0), CycleCommitMarker(2, at(3)))
    )
    capacity = GLOBAL_LOSS_RESERVE_BYTES + second.byte_size
    result = plan_overflow_admission((first,), second, capacity_bytes=capacity)
    assert result.retained == (second.candidate.order,)
    assert result.discarded == (first.candidate.order,)
    assert result.global_loss is not None
    assert result.global_loss.first_lost_at == at(1)
    assert result.global_loss.invalidation_order == second.candidate.order
