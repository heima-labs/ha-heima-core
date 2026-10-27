"""Bounded retention and identity-fenced writer-prefix bookkeeping, L0 §4.2/4.6."""

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_state import fact_identity_key
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.pending_facts import (
    BoundedPendingFacts,
    PendingFactLease,
    PreparedPendingFact,
    prepare_pending_fact,
)
from custom_components.heima.v3.runtime.retry_queue_policy import queued_fact_bytes
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder

SOURCE = FactSource("sensor", "sensor.a", None, None, None, "heima", "origin")
ANCHOR = datetime(2026, 10, 16, tzinfo=UTC)


def prepared(ordinal=1, *, cycle=1, micros=0, kind="state", value="on"):
    fact = build_house_fact(
        fact_type="signal",
        where=Location("casa"),
        value=value,
        when=format_instant(ANCHOR + timedelta(microseconds=micros)),
        source=SOURCE,
        confidence=1,
    ).fact
    return prepare_pending_fact(fact, AppendOrder(cycle, ordinal), kind)


def queue_for(*items, reserve=0, extra=0):
    return BoundedPendingFacts(
        capacity_bytes=sum(item.byte_size for item in items) + reserve + extra,
        reserved_bytes=reserve,
    )


@pytest.mark.parametrize("kind", ["state", "event"])
def test_preparation_preserves_complete_fact_order_and_distinguishes_event_identity(kind):
    item = prepared(kind=kind, value={"text": "città 🌡"})
    assert item.byte_size == len(queued_fact_bytes(item.fact, item.candidate.order))
    assert item.encoded == queued_fact_bytes(item.fact, item.candidate.order)
    assert item.candidate.kind == kind
    assert item.candidate.state_key == (fact_identity_key(item.fact) if kind == "state" else None)
    assert item.fact.value["text"] == "città 🌡"


@pytest.mark.parametrize(
    "kind,error", [("boundary", ValueError), ("unknown", ValueError), (True, TypeError)]
)
def test_non_fact_emission_kind_is_rejected(kind, error):
    with pytest.raises(error):
        prepared(kind=kind)


@pytest.mark.parametrize("offset,accepted", [(-1, False), (0, True), (1, True)])
def test_capacity_boundary_counts_canonical_bytes_and_reserved_metadata(offset, accepted):
    item = prepared()
    q = BoundedPendingFacts(capacity_bytes=item.byte_size + 13 + offset, reserved_bytes=13)
    assert q.try_append(item) is accepted
    assert q.queued_bytes == (item.byte_size if accepted else 0)
    assert q.pending_orders == ((item.candidate.order,) if accepted else ())
    assert q.reserved_bytes == 13
    assert q.capacity_bytes == item.byte_size + 13 + offset


def test_oversized_input_leaves_no_retained_item_or_consumed_order():
    item = prepared()
    q = BoundedPendingFacts(capacity_bytes=item.byte_size, reserved_bytes=1)
    assert q.try_append(item) is False
    assert q.pending_orders == ()
    assert q.queued_bytes == 0
    q.publish_capacity(item.byte_size + 1)
    assert q.try_append(item) is True


def test_filled_queue_does_not_collapse_state_or_drop_event_and_retry_uses_same_preparation():
    first, second = prepared(), prepared(2, value="off")
    q = BoundedPendingFacts(capacity_bytes=max(first.byte_size, second.byte_size), reserved_bytes=0)
    assert q.try_append(first)
    assert not q.try_append(second)
    assert q.pending_orders == (first.candidate.order,)
    lease = q.lease_through(first.candidate.order)
    q.acknowledge(lease)
    assert q.try_append(second)
    assert q.queued_bytes == second.byte_size


def test_new_budget_does_not_retroactively_drop_or_acknowledge_anything():
    a, b = prepared(), prepared(2)
    q = queue_for(a, b, reserve=17)
    assert q.try_append(a)
    lease = q.lease_through(a.candidate.order)
    q.publish_capacity(1)  # reserve itself exceeds the reduced test capacity
    assert q.capacity_bytes == 1
    assert q.queued_bytes == a.byte_size
    assert not q.try_append(b)
    q.retry(lease)
    assert q.pending_orders == (a.candidate.order,)
    q.publish_capacity(a.byte_size + b.byte_size + 17)
    assert q.try_append(b)


@pytest.mark.parametrize(
    "kind,values", [("state", ("on", "off", "on")), ("event", ("same", "same", "same"))]
)
def test_every_transition_and_repeated_event_is_preserved_in_one_instant(kind, values):
    items = tuple(prepared(i, kind=kind, value=value) for i, value in enumerate(values, 1))
    q = queue_for(*items)
    for item in items:
        assert q.try_append(item)
    lease = q.lease_through(items[-1].candidate.order)
    assert lease.items == items
    assert all(left is right for left, right in zip(lease.items, items, strict=True))
    assert q.queued_bytes == lease.byte_size == sum(item.byte_size for item in items)
    assert q.pending_orders == tuple(item.candidate.order for item in items)


def test_ack_prefix_keeps_later_pending_and_new_appends_counted_while_writer_runs():
    a, b, c = prepared(), prepared(2), prepared(1, cycle=2, micros=1)
    q = queue_for(a, b, c)
    assert q.try_append(a)
    assert q.try_append(b)
    lease = q.lease_through(a.candidate.order)
    assert lease.items == (a,)
    assert lease.byte_size == a.byte_size
    assert q.try_append(c)
    assert q.queued_bytes == a.byte_size + b.byte_size + c.byte_size
    with pytest.raises(RuntimeError):
        q.lease_through(c.candidate.order)
    q.acknowledge(lease)
    assert q.pending_orders == (b.candidate.order, c.candidate.order)
    assert q.queued_bytes == b.byte_size + c.byte_size
    q.acknowledge(q.lease_through(c.candidate.order))
    assert q.pending_orders == ()
    assert q.queued_bytes == 0


def test_failure_keeps_ordered_facts_and_new_attempt_rejects_old_equal_lease():
    a, b = prepared(), prepared(2)
    q = queue_for(a, b)
    assert q.try_append(a)
    assert q.try_append(b)
    old = q.lease_through(b.candidate.order)
    q.retry(old)
    assert q.queued_bytes == a.byte_size + b.byte_size
    current = q.lease_through(b.candidate.order)
    assert current == old and current is not old
    assert current.items[0].encoded is old.items[0].encoded
    for operation in (q.acknowledge, q.retry):
        with pytest.raises(RuntimeError):
            operation(old)
    assert q.pending_orders == (a.candidate.order, b.candidate.order)
    q.acknowledge(current)
    assert q.queued_bytes == 0


def test_foreign_and_completed_lease_cannot_remove_another_queues_prefix():
    a = prepared()
    q, other = queue_for(a), queue_for(a)
    assert q.try_append(a) and other.try_append(a)
    current, foreign = q.lease_through(a.candidate.order), other.lease_through(a.candidate.order)
    assert foreign == current
    with pytest.raises(RuntimeError):
        q.acknowledge(foreign)
    q.acknowledge(current)
    with pytest.raises(RuntimeError):
        q.acknowledge(current)
    with pytest.raises(RuntimeError):
        q.retry(current)
    assert other.queued_bytes == a.byte_size
    other.retry(foreign)


@pytest.mark.parametrize(
    "invalid",
    [
        prepared(),
        prepared(1, cycle=0),
        prepared(2, micros=-1),
        prepared(1, cycle=2),
        prepared(1, cycle=2, micros=-1),
    ],
)
def test_bad_order_or_cycle_time_rejected_without_mutating_queue(invalid):
    a, valid = prepared(), prepared(1, cycle=2, micros=1)
    q = queue_for(a, invalid, valid)
    assert q.try_append(a)
    with pytest.raises(ValueError):
        q.try_append(invalid)
    assert q.pending_orders == (a.candidate.order,)
    assert q.try_append(valid)
    assert q.queued_bytes == a.byte_size + valid.byte_size


def test_same_cycle_later_edge_instant_preserves_pending_order():
    first, later = prepared(), prepared(2, micros=1)
    q = queue_for(first, later)
    assert q.try_append(first)
    assert q.try_append(later)
    assert q.pending_orders == (first.candidate.order, later.candidate.order)


def test_ack_retains_only_high_water_metadata_and_rejects_old_order_after_empty():
    a = prepared()
    q = queue_for(a, extra=100)
    assert q.try_append(a)
    q.acknowledge(q.lease_through(a.candidate.order))
    with pytest.raises(ValueError):
        q.try_append(a)
    b = prepared(9, cycle=3, micros=1)
    assert q.try_append(b)
    assert q.pending_orders == (b.candidate.order,)


def test_empty_or_missing_prefix_rejects_without_leaving_a_lease_open():
    a = prepared()
    q = queue_for(a)
    for end in (a.candidate.order, AppendOrder(0, 1)):
        with pytest.raises(KeyError):
            q.lease_through(end)
    assert q.try_append(a)
    with pytest.raises(KeyError):
        q.lease_through(AppendOrder(1, 2))
    q.retry(q.lease_through(a.candidate.order))
    with pytest.raises(TypeError):
        q.lease_through(None)
    with pytest.raises(TypeError):
        q.try_append(a.fact)
    for operation in (q.acknowledge, q.retry):
        with pytest.raises(TypeError):
            operation(None)


@pytest.mark.parametrize(
    "capacity,reserve,error",
    [
        (0, 0, ValueError),
        (-1, 0, ValueError),
        (True, 0, TypeError),
        (1.0, 0, TypeError),
        (1, True, TypeError),
        (1, -1, ValueError),
        (1, 2, ValueError),
    ],
)
def test_constructor_byte_bounds(capacity, reserve, error):
    with pytest.raises(error):
        BoundedPendingFacts(capacity_bytes=capacity, reserved_bytes=reserve)


def test_reserve_equal_to_capacity_is_valid_but_admits_no_fact_and_bad_update_is_atomic():
    q = BoundedPendingFacts(capacity_bytes=1, reserved_bytes=1)
    assert not q.try_append(prepared())
    for capacity in (0, -1, True, 1.0):
        with pytest.raises((TypeError, ValueError)):
            q.publish_capacity(capacity)
    assert q.capacity_bytes == 1
    assert q.queued_bytes == 0


def test_records_are_factory_only_frozen_and_slotted():
    item = prepared()
    q = queue_for(item)
    assert q.try_append(item)
    lease = q.lease_through(item.candidate.order)
    for cls in (PreparedPendingFact, PendingFactLease):
        with pytest.raises(TypeError):
            cls()
    for record, field, value in (
        (item, "encoded", b"bad"),
        (lease, "items", ()),
        (lease, "byte_size", 0),
    ):
        with pytest.raises(FrozenInstanceError):
            setattr(record, field, value)
        assert not hasattr(record, "__dict__")


@settings(deadline=None)
@given(
    st.lists(
        st.tuples(st.sampled_from(["append", "ack", "retry", "resize"]), st.integers(0, 3)),
        max_size=40,
    )
)
def test_generated_capacity_handoff_failures_preserve_order_and_exact_byte_accounting(operations):
    q = BoundedPendingFacts(capacity_bytes=1500, reserved_bytes=31)
    expected = []
    next_order = 1
    for operation, count in operations:
        if operation == "append":
            item = prepared(next_order, kind="event", value="same")
            fits = (
                sum(item.byte_size for item in expected) + 31 + item.byte_size <= q.capacity_bytes
            )
            assert q.try_append(item) is fits
            if fits:
                expected.append(item)
                next_order += 1
        elif operation == "resize":
            q.publish_capacity((count + 1) * 500)
        elif expected:
            selected = expected[: min(count + 1, len(expected))]
            lease = q.lease_through(selected[-1].candidate.order)
            assert list(lease.items) == selected
            assert lease.byte_size == sum(item.byte_size for item in selected)
            if operation == "ack":
                q.acknowledge(lease)
                expected = expected[len(selected) :]
            else:
                q.retry(lease)
        assert q.pending_orders == tuple(item.candidate.order for item in expected)
        assert q.queued_bytes == sum(item.byte_size for item in expected)


def test_prepared_bytes_are_shared_without_reserialization_during_retry(monkeypatch):
    from custom_components.heima.v3.runtime import pending_facts

    item = prepared()
    original_fact, original_bytes = item.fact, item.encoded

    def forbidden(*args, **kwargs):
        raise AssertionError("Handoff must reuse prepared immutable bytes")

    monkeypatch.setattr(pending_facts, "queued_fact_bytes", forbidden)
    q = queue_for(item)
    assert q.try_append(item)
    first = q.lease_through(item.candidate.order)
    q.retry(first)
    second = q.lease_through(item.candidate.order)
    assert second.items[0].fact is original_fact
    assert second.items[0].encoded is original_bytes
    q.acknowledge(second)
    assert q.queued_bytes == 0
