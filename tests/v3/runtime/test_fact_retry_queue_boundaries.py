"""Real cycle boundaries share fact bytes, overflow and writer leases."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_commit import CycleCommitMarker
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.fact_retry_queue import FactRetryQueue
from custom_components.heima.v3.runtime.pending_cycle_marker import prepare_pending_cycle_marker
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.queue_loss import (
    GLOBAL_LOSS_RESERVE_BYTES as RESERVE,
)
from custom_components.heima.v3.runtime.queue_loss import LossStreamBinding, StreamQueueLoss
from custom_components.heima.v3.runtime.state_acceptance import (
    AppendOrder,
    StateAcceptanceCoordinator,
)
from custom_components.heima.v3.runtime.state_producers import PreparedStateProducerGeneration

WHERE = Location("casa")
SOURCE = FactSource("sensor", "sensor.a", correlation_id="origin")
BINDINGS = (
    LossStreamBinding("state.signal", "state", "signal", WHERE),
    LossStreamBinding("event.signal", "event", "signal", WHERE),
)


def at(second: int):
    return format_instant(datetime(2026, 10, 20, tzinfo=UTC) + timedelta(seconds=second))


def fact(cycle: int, kind: str = "state", size: int = 50):
    record = build_house_fact(
        fact_type="signal",
        where=WHERE,
        value="x" * size,
        when=at(cycle),
        source=SOURCE,
        confidence=1,
    ).fact
    return prepare_pending_fact(record, AppendOrder(cycle, 1), kind)


def marker(cycle: int, *, ordinals: int = 0):
    generation = object.__new__(PreparedStateProducerGeneration)
    owner = StateAcceptanceCoordinator(lambda: generation, lambda _: None, last_cycle_id=cycle - 1)
    context = owner.begin_cycle(at(cycle), "marker")
    owner.capture_input_barrier(context)
    for _ in range(ordinals):
        owner.allocate_order(context)
    return prepare_pending_cycle_marker(
        owner.complete_cycle(context), CycleCommitMarker(cycle, at(cycle + 1))
    )


@pytest.mark.parametrize("offset,fact_retained", [(-1, False), (0, True), (1, True)])
def test_boundary_and_fact_share_exact_capacity_and_one_lease(offset, fact_retained):
    record = fact(1)
    boundary = marker(1, ordinals=1)
    queue = FactRetryQueue(
        BINDINGS, capacity_bytes=RESERVE + record.byte_size + boundary.byte_size + offset
    )
    assert queue.admit(record).retained
    admission = queue.admit_boundary(boundary)
    assert admission.retained
    assert queue.accounted_bytes <= queue.capacity_bytes
    if fact_retained:
        assert queue.pending_orders == (record.candidate.order, boundary.candidate.order)
        assert queue.accounted_bytes == RESERVE + record.byte_size + boundary.byte_size
        attempt = queue.lease_through(boundary.candidate.order)
        assert attempt.lease is not None and attempt.lease.items == (record,)
        assert attempt.boundaries == (boundary,)
        queue.acknowledge(attempt)
        assert queue.pending_orders == ()
        assert queue.accounted_bytes == RESERVE
    else:
        assert admission.discarded == (record.candidate.order,)
        assert queue.global_loss is not None
        assert queue.pending_boundaries == (boundary,)


def test_boundary_admission_evicts_event_before_protected_marker():
    event = fact(1, "event", 1)
    boundary = marker(2)
    loss = StreamQueueLoss("event.signal", at(1), at(1))
    capacity = RESERVE + max(
        event.byte_size, boundary.byte_size + len(loss.projection().canonical_bytes)
    )
    queue = FactRetryQueue(BINDINGS, capacity_bytes=capacity)
    assert queue.admit(event).retained
    admitted = queue.admit_boundary(boundary)
    assert admitted.discarded == (event.candidate.order,)
    assert queue.pending_boundaries == (boundary,)
    assert queue.pending_orders == (boundary.candidate.order,)
    assert queue.stream_losses == (loss,)
    assert queue.global_loss is None


@given(st.integers(min_value=2, max_value=20))
def test_boundary_global_fifo_and_inflight_detachment(last_cycle):
    old = marker(1)
    new = marker(last_cycle)
    queue = FactRetryQueue(BINDINGS, capacity_bytes=RESERVE + max(old.byte_size, new.byte_size))
    assert queue.admit_boundary(old).retained
    attempt = queue.lease_through(old.candidate.order)
    assert attempt.boundaries == (old,)
    admission = queue.admit_boundary(new)
    assert admission.discarded == (old.candidate.order,)
    assert queue.pending_boundaries == (new,)
    assert queue.detached_in_flight_bytes == old.byte_size
    assert queue.global_loss is not None
    assert queue.global_loss.first_lost_at == at(1)
    assert queue.global_discarded_counts == (0, 1)
    assert queue.discarded_by_stream == {}
    queue.retry(attempt)
    assert queue.detached_in_flight_bytes == 0
    assert queue.pending_boundaries == (new,)


def test_later_fact_can_evict_oldest_boundary_only_under_global_overflow():
    boundary = marker(1)
    incoming = fact(2)
    queue = FactRetryQueue(BINDINGS, capacity_bytes=RESERVE + incoming.byte_size)
    assert queue.admit_boundary(boundary).retained
    admission = queue.admit(incoming)
    assert admission.discarded == (boundary.candidate.order,)
    assert queue.pending_orders == (incoming.candidate.order,)
    assert queue.global_loss is not None


def test_boundary_prevents_further_same_cycle_fact_admission():
    queue = FactRetryQueue(BINDINGS, capacity_bytes=RESERVE + 100_000)
    boundary = marker(1)
    queue.admit_boundary(boundary)
    with pytest.raises(ValueError, match="increase strictly"):
        queue.admit_boundary(boundary)
    with pytest.raises(ValueError, match="increase strictly"):
        queue.admit(fact(1))


def test_old_boundary_ack_preserves_later_boundary_and_its_budget_charge():
    old, new = marker(1), marker(2)
    queue = FactRetryQueue(BINDINGS, capacity_bytes=RESERVE + old.byte_size + new.byte_size)
    queue.admit_boundary(old)
    attempt = queue.lease_through(old.candidate.order)
    queue.admit_boundary(new)
    queue.acknowledge(attempt)
    assert queue.pending_boundaries == (new,)
    assert queue.accounted_bytes == RESERVE + new.byte_size


def test_oversized_boundary_is_lost_with_a_global_marker_only_attempt():
    boundary = marker(1)
    queue = FactRetryQueue(BINDINGS, capacity_bytes=RESERVE)
    outcome = queue.admit_boundary(boundary)
    assert not outcome.retained
    assert outcome.discarded == (boundary.candidate.order,)
    assert queue.pending_orders == ()
    assert queue.accounted_bytes == RESERVE
    assert queue.global_loss is not None
    assert queue.global_loss.first_lost_at == at(1)
    attempt = queue.lease_through(boundary.candidate.order)
    assert attempt.lease is None and attempt.boundaries == ()
    assert attempt.global_loss is queue.global_loss


def test_boundary_loss_after_closure_opens_counted_new_epoch():
    queue = FactRetryQueue(BINDINGS, capacity_bytes=RESERVE)
    first = fact(1, size=500)
    assert not queue.admit(first).retained
    old = queue.global_loss
    queue.acknowledge(queue.lease_through(first.candidate.order))
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None, last_cycle_id=1)
    context = coordinator.begin_cycle(at(2), "closure")
    coordinator.capture_input_barrier(context)
    queue.begin_global_closure(coordinator.complete_cycle(context), old)
    boundary = marker(3)
    assert queue.admit_boundary(boundary).discarded == (boundary.candidate.order,)
    assert queue.closure_new_epoch_count == 1
    assert queue.global_discarded_counts == (0, 1)
    queue.complete_global_closure()
    queue.acknowledge(queue.lease_new_epoch_opening())
    second = queue.global_loss
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None, last_cycle_id=3)
    context = coordinator.begin_cycle(at(4), "closure")
    coordinator.capture_input_barrier(context)
    queue.begin_global_closure(coordinator.complete_cycle(context), second)
    queue.admit_boundary(marker(5))
    assert queue.closure_new_epoch_count == 2
    assert queue.global_discarded_counts == (0, 1)


def test_boundary_overflow_counts_every_discarded_kind_and_earliest_loss():
    old_boundary = marker(1)
    old_fact = fact(2, size=200)
    incoming = marker(3)
    queue = FactRetryQueue(BINDINGS, capacity_bytes=100_000)
    queue.admit_boundary(old_boundary)
    queue.admit(old_fact)
    queue.publish_capacity(RESERVE)
    discarded = queue.admit_boundary(incoming).discarded
    assert discarded == (
        incoming.candidate.order,
        old_boundary.candidate.order,
        old_fact.candidate.order,
    )
    assert queue.global_discarded_counts == (1, 2)
    assert queue.global_loss.first_lost_at == at(1)


def test_global_boundary_extensions_keep_aggregate_count():
    queue = FactRetryQueue(BINDINGS, capacity_bytes=RESERVE)
    queue.admit_boundary(marker(1))
    queue.admit_boundary(marker(3))
    assert queue.global_discarded_counts == (0, 2)
    assert queue.discarded_by_stream == {}


def test_global_closure_rejects_pending_cycle_marker_after_last_fact_ordinal():
    boundary = marker(2)
    queue = FactRetryQueue(BINDINGS, capacity_bytes=RESERVE + boundary.byte_size)
    oversized = fact(1, size=500)
    assert not queue.admit(oversized).retained
    opening = queue.lease_through(oversized.candidate.order)
    queue.acknowledge(opening)
    assert queue.admit_boundary(boundary).retained
    expected = queue.global_loss
    assert expected is not None
    generation = object.__new__(PreparedStateProducerGeneration)
    owner = StateAcceptanceCoordinator(lambda: generation, lambda _: None, last_cycle_id=1)
    context = owner.begin_cycle(at(2), "closure")
    owner.capture_input_barrier(context)
    full_boundary = owner.complete_cycle(context)
    with pytest.raises(ValueError, match="pending"):
        queue.begin_global_closure(full_boundary, expected)
