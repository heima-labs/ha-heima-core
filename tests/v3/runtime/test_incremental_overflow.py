"""Incremental pressure must preserve L0 §4.6 without scanning unrelated facts."""

from itertools import islice
from unittest.mock import patch

import pytest

from custom_components.heima.v3.runtime.pending_facts import BoundedPendingFacts
from custom_components.heima.v3.runtime.queue_loss import StreamQueueLoss
from tests.v3.runtime.test_fact_retry_queue import RESERVE, item, queue


def test_pressure_does_not_snapshot_all_pending_facts(monkeypatch):
    records = [item(n, kind="event", text=0) for n in range(1, 101)]
    q = queue(RESERVE + sum(i.byte_size for i in records))
    for record in records:
        q.admit(record)

    def forbidden(*args, **kwargs):
        raise AssertionError("Overflow scanned the entire pending payload index")

    monkeypatch.setattr(BoundedPendingFacts, "snapshot", forbidden)
    result = q.admit(item(101, kind="event", text=0))
    assert result.retained
    assert records[0].candidate.order in result.discarded
    assert q.accounted_bytes <= q.capacity_bytes


@pytest.mark.parametrize("count", [10, 1000])
def test_pressure_serializes_only_changed_loss_markers(count):
    records = [item(n, kind="event", text=0) for n in range(1, count + 1)]
    q = queue(RESERVE + sum(i.byte_size for i in records))
    for record in records:
        q.admit(record)
    new = item(count + 1, kind="event", text=0)
    with patch.object(
        StreamQueueLoss, "projection", autospec=True, side_effect=StreamQueueLoss.projection
    ) as calls:
        result = q.admit(new)
    assert result.retained
    # Work may depend on losses, never on the unrelated retained population.
    assert calls.call_count <= 8 * (len(result.discarded) + 1)


from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.eviction_index import _OrderHeap
from custom_components.heima.v3.runtime.retry_queue_policy import retry_eviction_priority
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder


def test_superseded_priority_uses_append_order_not_time_of_demotion():
    a, b, newer_b, newer_a = (
        item(1, key="a"),
        item(2, key="b"),
        item(3, key="b"),
        item(4, key="a"),
    )
    q = queue()
    for i in (a, b, newer_b, newer_a):
        q.admit(i)
    # b was demoted before a, but a is the oldest superseded transition.
    q.publish_capacity(RESERVE + sum(i.byte_size for i in (b, newer_b, newer_a)) + 200)
    result = q.admit(item(5, kind="event", text=0))
    assert result.discarded[0] == a.candidate.order
    assert newer_a.candidate.order in q.pending_orders
    assert newer_b.candidate.order in q.pending_orders


def assert_indexes_match_retained(q):
    records = q._pending.snapshot().items
    expected = retry_eviction_priority(tuple(i.candidate for i in records))
    dummy = item(10000)
    assert (
        tuple(islice(q._index.superseded(dummy, False), len(expected.superseded_states) + 1))
        == expected.superseded_states
    )
    assert tuple(islice(q._index.events(dummy, False), len(expected.events) + 1)) == expected.events
    assert len(q._index._superseded._orders) == len(expected.superseded_states)
    assert len(q._index._superseded._positions) == len(expected.superseded_states)
    latest = {}
    for i in records:
        if i.candidate.kind == "state":
            latest[i.candidate.state_key] = i.candidate.order
    assert q._index._latest == latest


@given(
    st.lists(
        st.tuples(
            st.sampled_from(["state", "event"]),
            st.sampled_from("abc"),
            st.integers(0, 1500),
            st.integers(0, 5),
            st.integers(0, 5000),
        ),
        min_size=1,
        max_size=100,
    )
)
@settings(max_examples=100, deadline=None)
def test_generated_pressure_settlement_and_budget_changes_keep_exact_bounded_indexes(sequence):
    q = queue(RESERVE + 3000)
    active = None
    for n, (kind, key, size, action, capacity) in enumerate(sequence, 1):
        q.publish_capacity(RESERVE + capacity)
        incoming = item(n, kind=kind, key=key, text=size)
        q.admit(incoming)
        assert q.accounted_bytes <= q.capacity_bytes
        assert_indexes_match_retained(q)
        if active is not None:
            if action % 2:
                q.acknowledge(active)
            else:
                q.retry(active)
            active = None
            assert_indexes_match_retained(q)
        elif action >= 3:
            try:
                active = q.lease_through(incoming.candidate.order)
            except KeyError:
                pass  # Empty queue and no pending marker after an earlier ack.
    if active is not None:
        q.acknowledge(active)
    assert_indexes_match_retained(q)


@given(st.lists(st.integers(-1000, 1000), unique=True, max_size=100))
@settings(max_examples=150, deadline=None)
def test_heap_arbitrary_insertion_removal_keeps_sorted_prefix_and_no_stale_refs(values):
    heap = _OrderHeap()
    orders = [AppendOrder(v, 1) for v in values]
    for order in orders:
        heap.add(order)
    assert list(islice(heap.ordered(), len(heap._orders) + 1)) == sorted(
        orders, key=lambda o: (o.cycle_id, o.ordinal)
    )
    for position, order in enumerate(orders):
        heap.discard(order)
        heap.discard(order)  # Absent removal is harmless; includes the empty boundary.
        expected = sorted(orders[position + 1 :], key=lambda o: (o.cycle_id, o.ordinal))
        assert list(islice(heap.ordered(), len(heap._orders) + 1)) == expected
        assert len(heap._orders) == len(expected) == len(heap._positions)


@pytest.mark.parametrize(
    "variant,error",
    [
        ("mutable", TypeError),
        ("wrong_order", TypeError),
        ("duplicate", ValueError),
        ("unknown", KeyError),
        ("retained_type", TypeError),
        ("bytes_type", TypeError),
        ("reserve_type", TypeError),
        ("reserve_negative", ValueError),
        ("retain_discarded", ValueError),
        ("lose_without_discard", ValueError),
        ("bad_accounting", ValueError),
        ("over_capacity", ValueError),
    ],
)
def test_delta_rejects_invalid_changes_before_mutating(variant, error):
    q = BoundedPendingFacts(capacity_bytes=100_000, reserved_bytes=RESERVE)
    a, b = item(1), item(2)
    q.try_append(a)
    options = dict(
        discarded=(a.candidate.order,),
        retained=True,
        payload_bytes=b.byte_size,
        reserved_bytes=RESERVE,
    )
    if variant == "mutable":
        options["discarded"] = [a.candidate.order]
    elif variant == "wrong_order":
        options["discarded"] = (None,)
    elif variant == "duplicate":
        options["discarded"] *= 2
    elif variant == "unknown":
        options["discarded"] = (AppendOrder(99, 1),)
    elif variant == "retained_type":
        options["retained"] = 1
    elif variant == "bytes_type":
        options["payload_bytes"] = True
    elif variant == "reserve_type":
        options["reserved_bytes"] = True
    elif variant == "reserve_negative":
        options["reserved_bytes"] = -1
    elif variant == "retain_discarded":
        options["discarded"] += (b.candidate.order,)
    elif variant == "lose_without_discard":
        options["retained"] = False
    elif variant == "bad_accounting":
        options["payload_bytes"] += 1
    else:
        options["reserved_bytes"] = 100_000
    before = q.snapshot()
    with pytest.raises(error):
        q._apply_loss_delta(b, **options)
    q.require_snapshot(before)
    assert q.snapshot().items == (a,)


def test_delta_consumes_lost_high_water_rotates_snapshot_and_retains_worker_refs():
    q = BoundedPendingFacts(capacity_bytes=100_000, reserved_bytes=RESERVE)
    a, b = item(1), item(2)
    q.try_append(a)
    lease = q.lease_through(a.candidate.order)
    before = q.snapshot()
    removed = q._apply_loss_delta(
        b,
        (a.candidate.order, b.candidate.order),
        retained=False,
        payload_bytes=0,
        reserved_bytes=RESERVE,
    )
    assert removed == (a,) and removed[0] is a
    assert q.detached_in_flight_bytes == a.byte_size
    with pytest.raises(RuntimeError):
        q.require_snapshot(before)
    with pytest.raises(ValueError):
        q.try_append(b)
    q.acknowledge(lease)
    assert q.pending_orders == ()


def test_repeated_full_drain_releases_all_index_refs():
    q = queue()
    for n in range(1, 100):
        for ordinal in range(1, 6):
            incoming = item(n, ordinal=ordinal)
            q.admit(incoming)
        q.acknowledge(q.lease_through(incoming.candidate.order))
        assert q._index._latest == {} and q._index._events == {}
        assert q._index._superseded._orders == []
        assert q._index._superseded._positions == {}


def test_exact_available_budget_event_is_still_in_ordinary_eviction_tier():
    old, new = item(1, text=0), item(2, kind="event", text=500)
    q = queue(RESERVE + new.byte_size)
    q.admit(old)
    result = q.admit(new)
    assert result.retained is False
    assert result.discarded == (new.candidate.order,)
    assert q.pending_orders == (old.candidate.order,)
    assert q.global_loss is None
    assert q.stream_losses[0].stream_ref == "event.a"
    from custom_components.heima.v3.runtime.overflow_admission import (
        overflow_fact_entry,
        plan_overflow_admission,
    )

    def entry(i):
        return overflow_fact_entry(
            q._bindings[(i.candidate.kind, i.fact.fact_type, i.fact.where)], i
        )

    plan = plan_overflow_admission((entry(old),), entry(new), capacity_bytes=q.capacity_bytes)
    assert plan.retained == (old.candidate.order,)
    assert plan.discarded == (new.candidate.order,)


def test_legacy_retention_exact_capacity_and_accounting_still_work():
    a, b = item(1), item(2)
    q = BoundedPendingFacts(
        capacity_bytes=a.byte_size + b.byte_size + RESERVE, reserved_bytes=RESERVE
    )
    q.try_append(a)
    q._retain_after_overflow(
        q.snapshot(), b, (a.candidate.order, b.candidate.order), reserved_bytes=RESERVE
    )
    assert q.queued_bytes == a.byte_size + b.byte_size
    assert q.snapshot().reserved_bytes == RESERVE


def test_repeated_zero_reserve_empty_deltas_cannot_revive_snapshot():
    q = BoundedPendingFacts(capacity_bytes=10_000, reserved_bytes=0)
    a, b, c = item(1), item(2), item(3)
    for incoming in (a, b):
        q._apply_loss_delta(
            incoming, (incoming.candidate.order,), retained=False, payload_bytes=0, reserved_bytes=0
        )
    previous = q.snapshot()
    q._apply_loss_delta(c, (c.candidate.order,), retained=False, payload_bytes=0, reserved_bytes=0)
    assert q.queued_bytes == 0 and q.snapshot().reserved_bytes == 0
    with pytest.raises(RuntimeError):
        q.require_snapshot(previous)


def test_indexed_delta_exposes_boolean_stream_replacement():
    from custom_components.heima.v3.runtime.overflow_admission import plan_indexed_overflow
    from tests.v3.runtime.test_overflow_admission import entry

    incoming = entry(1, "event", size=1)
    result = plan_indexed_overflow(
        incoming,
        payload_bytes=0,
        capacity_bytes=RESERVE + 1000,
        stream_losses={},
        stream_loss_bytes=0,
        global_loss=None,
        superseded_states=(),
        events=(incoming,),
        all_entries=(),
    )
    assert result.replace_streams is False
    assert result.retained_incoming is True


def test_bulk_loss_serialization_depends_on_changed_streams_not_discard_count():
    records = [item(n, kind="event", text=0) for n in range(1, 1001)]
    q = queue(RESERVE + sum(i.byte_size for i in records))
    for record in records:
        q.admit(record)
    q.publish_capacity(RESERVE + 2000)
    incoming = item(1001, kind="event", text=0)
    with patch.object(
        StreamQueueLoss, "projection", autospec=True, side_effect=StreamQueueLoss.projection
    ) as calls:
        result = q.admit(incoming)
    assert len(result.discarded) > 990
    assert calls.call_count <= 3
    assert len(q.stream_losses) == 1
    assert q.stream_losses[0].first_lost_at == records[0].fact.when
    assert q.accounted_bytes <= q.capacity_bytes


def test_indexed_delta_is_frozen_slotted_and_preserves_prepared_metadata():
    from dataclasses import FrozenInstanceError

    from custom_components.heima.v3.runtime.overflow_admission import (
        _staged_fact_entry,
        plan_indexed_overflow,
    )

    q = queue()
    record = item(1)
    binding = q._bindings[(record.candidate.kind, record.fact.fact_type, record.fact.where)]
    entry = _staged_fact_entry(binding, record)
    assert entry.candidate is record.candidate
    assert entry.when == entry.loss_start == record.fact.when
    assert entry.byte_size == record.byte_size and entry.stream_ref == binding.stream_ref
    result = plan_indexed_overflow(
        entry,
        payload_bytes=0,
        capacity_bytes=q.capacity_bytes,
        stream_losses={},
        stream_loss_bytes=0,
        global_loss=None,
        superseded_states=(),
        events=(),
        all_entries=(),
    )
    assert not hasattr(result, "__dict__")
    with pytest.raises(FrozenInstanceError):
        result.payload_bytes = 1
