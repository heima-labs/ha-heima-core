"""L0 §4.6: loss coalescing and distinct global history/invalidation boundaries."""

import json
from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import EvidenceInstant, format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.payloads import (
    MAX_PAYLOAD_BYTES,
    MAX_SAFE_INTEGER,
    PayloadErrorCode,
    PayloadValidationError,
)
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.queue_loss import (
    GLOBAL_LOSS_RESERVE_BYTES,
    GlobalQueueLoss,
    LossStreamBinding,
    StreamQueueLoss,
    advance_global_invalidation,
    extend_global_loss,
    fact_queue_loss,
    merge_stream_losses,
    open_global_loss,
    validate_loss_stream_bindings,
)
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder

ANCHOR = datetime(2026, 10, 16, tzinfo=UTC)
SOURCE = FactSource("sensor", "sensor.a", None, None, None, "heima", "origin")


def at(seconds=0, micros=0):
    return format_instant(ANCHOR + timedelta(seconds=seconds, microseconds=micros))


def binding(ref="s", *, kind="state", fact_type="signal", where=None):
    return LossStreamBinding(ref, kind, fact_type, Location("casa") if where is None else where)


def item(*, kind="state", fact_type="signal", where=None, when=None):
    fact = build_house_fact(
        fact_type=fact_type,
        where=Location("casa") if where is None else where,
        when=at() if when is None else when,
        value="on",
        confidence=1,
        source=SOURCE,
    ).fact
    return prepare_pending_fact(fact, AppendOrder(1, 1), kind)


def global_loss():
    return open_global_loss(at(1), at(2), at(5), AppendOrder(5, 3))


@pytest.mark.parametrize("kind", ["state", "event"])
def test_one_fact_loss_has_its_declared_stream_and_exact_when_without_payload(kind):
    pending = item(kind=kind)
    loss = fact_queue_loss(binding(kind=kind), pending)
    assert loss == StreamQueueLoss("s", at(), at())
    data = json.loads(loss.projection().canonical_bytes)
    assert data == {
        "reason": "queue_overflow",
        "scope": "stream",
        "stream_ref": "s",
        "first_lost_at": at(),
        "last_lost_at": at(),
    }
    assert not hasattr(loss, "fact")
    assert not hasattr(loss, "value")
    assert pending.fact.value == "on"


@pytest.mark.parametrize(
    "different",
    [
        binding(kind="event"),
        binding(fact_type="other"),
        binding(where=Location("room", room_id="a")),
    ],
)
def test_fact_loss_rejects_wrong_kind_what_or_where(different):
    with pytest.raises(ValueError):
        fact_queue_loss(different, item())


def test_fact_loss_requires_concrete_prepared_inputs():
    with pytest.raises(TypeError):
        fact_queue_loss(None, item())
    with pytest.raises(TypeError):
        fact_queue_loss(binding(), item().fact)


def test_compact_refs_do_not_copy_long_canonical_location_ids_into_loss_markers():
    place = Location("room", room_id="a" * 20_000)
    pending = item(where=place)
    loss = fact_queue_loss(binding(where=place), pending)
    assert len(pending.encoded) > MAX_PAYLOAD_BYTES
    assert len(loss.projection().canonical_bytes) < MAX_PAYLOAD_BYTES
    assert loss.stream_ref == "s"


@pytest.mark.parametrize(
    "registrations,error",
    [
        ((), None),
        ((binding(), binding()), None),
        ((binding(), binding("e", kind="event")), None),
        ((binding(), binding("t")), ValueError),
        ((binding(), binding("r", where=Location("room", room_id="a"))), None),
        ((binding(), binding(where=Location("room", room_id="a"))), ValueError),
        ((binding(), binding(fact_type="other")), ValueError),
        ((binding(), binding(kind="event")), ValueError),
        ([], TypeError),
        ((None,), TypeError),
    ],
)
def test_staged_binding_bijection_table(registrations, error):
    if error is None:
        validate_loss_stream_bindings(registrations)
    else:
        with pytest.raises(error):
            validate_loss_stream_bindings(registrations)


@pytest.mark.parametrize(
    "changes,error",
    [
        ({"stream_ref": ""}, ValueError),
        ({"stream_ref": 1}, TypeError),
        ({"stream_ref": "\ud800"}, PayloadValidationError),
        ({"kind": True}, TypeError),
        ({"kind": "boundary"}, ValueError),
        ({"fact_type": "bad..type"}, ValueError),
        ({"where": None}, TypeError),
    ],
)
def test_invalid_staging_reference_kind_and_location(changes, error):
    args = dict(stream_ref="s", kind="state", fact_type="signal", where=Location("casa"))
    args.update(changes)
    with pytest.raises(error):
        LossStreamBinding(**args)


@pytest.mark.parametrize("offset,accepted", [(-1, True), (0, True), (1, False)])
def test_full_stream_marker_byte_boundary_is_proved_at_staging(offset, accepted):
    overhead = len(StreamQueueLoss("x", at(), at()).projection().canonical_bytes) - 1
    ref = "x" * (MAX_PAYLOAD_BYTES - overhead + offset)
    if accepted:
        staged = binding(ref)
        marker = fact_queue_loss(staged, item())
        assert len(marker.projection().canonical_bytes) == MAX_PAYLOAD_BYTES + offset
    else:
        with pytest.raises(PayloadValidationError) as caught:
            binding(ref)
        assert caught.value.code is PayloadErrorCode.SIZE


def test_multiroom_binding_owns_base_location_and_canonical_room_set():
    class Alternate(Location):
        @property
        def key(self):
            return ("wrong",)

    place = Alternate("rooms", room_ids=frozenset({"b", "a"}))
    staged = binding(where=place)
    assert type(staged.where) is Location
    assert staged.where is not place
    validate_loss_stream_bindings(
        (staged, binding(where=Location("rooms", room_ids=frozenset({"a", "b"}))))
    )


@pytest.mark.parametrize(
    "left,right,expected",
    [
        ((1, 1), (1, 1), (1, 1)),
        ((1, 3), (2, 4), (1, 4)),
        ((3, 5), (1, 2), (1, 5)),
        ((1, 8), (2, 3), (1, 8)),
    ],
)
def test_stream_loss_merge_table(left, right, expected):
    first = StreamQueueLoss("s", at(left[0]), at(left[1]))
    second = StreamQueueLoss("s", at(right[0]), at(right[1]))
    assert merge_stream_losses(first, second) == StreamQueueLoss(
        "s", at(expected[0]), at(expected[1])
    )


def test_loss_merge_rejects_foreign_stream_and_malformed_ranges():
    a = StreamQueueLoss("s", at(), at())
    with pytest.raises(ValueError):
        merge_stream_losses(a, StreamQueueLoss("e", at(), at()))
    for left, right in ((None, a), (a, None)):
        with pytest.raises(TypeError):
            merge_stream_losses(left, right)
    with pytest.raises(ValueError):
        StreamQueueLoss("s", at(1), at(1, -1))
    with pytest.raises(ValueError):
        StreamQueueLoss("s", EvidenceInstant("invalid"), at())


def test_global_open_preserves_earlier_replaced_losses_and_distinct_invalidation():
    marker = open_global_loss(
        at(3),
        at(4),
        at(10),
        AppendOrder(10, 3),
        replaced_losses=(StreamQueueLoss("s", at(1), at(2)), StreamQueueLoss("e", at(6), at(7))),
    )
    assert marker.first_lost_at == at(1)
    assert marker.last_lost_at == at(7)
    assert marker.invalidated_at == at(10)
    assert marker.invalidation_order == AppendOrder(10, 3)
    data = json.loads(marker.projection().canonical_bytes)
    assert data == {
        "reason": "queue_overflow",
        "scope": "global",
        "first_lost_at": at(1),
        "last_lost_at": at(7),
        "invalidated_at": at(10),
        "invalidation_cycle_id": 10,
        "invalidation_ordinal": 3,
    }
    assert not hasattr(marker, "end")
    assert "stream_ref" not in data


@pytest.mark.parametrize(
    "replaced,error",
    [([], TypeError), ((None,), TypeError), ((StreamQueueLoss("s", at(6), at(6)),), ValueError)],
)
def test_global_open_rejects_invalid_replacement_snapshot_or_future_loss(replaced, error):
    with pytest.raises(error):
        open_global_loss(at(1), at(2), at(5), AppendOrder(5, 3), replaced_losses=replaced)


def test_global_extension_keeps_invalidation_even_for_a_later_ordinary_loss():
    marker = global_loss()
    later = extend_global_loss(marker, at(0), at(9))
    assert later.first_lost_at == at(0)
    assert later.last_lost_at == at(9)
    assert later.invalidated_at == at(5)
    assert later.invalidation_order == AppendOrder(5, 3)
    assert marker.first_lost_at == at(1)
    with pytest.raises(TypeError):
        extend_global_loss(None, at(), at())
    with pytest.raises(ValueError):
        extend_global_loss(marker, at(3), at(2))


@pytest.mark.parametrize(
    "when,order,valid",
    [
        (at(5), AppendOrder(5, 3), True),
        (at(5), AppendOrder(5, 4), True),
        (at(5, 1), AppendOrder(6, 1), True),
        (at(5), AppendOrder(5, 2), False),
        (at(5, 1), AppendOrder(5, 3), False),
        (at(5, 1), AppendOrder(5, 4), True),
        (at(5, -1), AppendOrder(5, 4), False),
        (at(5), AppendOrder(6, 1), False),
        (at(5, -1), AppendOrder(6, 1), False),
    ],
)
def test_invalidation_order_and_cycle_time_boundaries(when, order, valid):
    marker = global_loss()
    if valid:
        newer = advance_global_invalidation(marker, when, order)
        assert newer.invalidated_at == when
        assert newer.invalidation_order == order
        assert (newer.first_lost_at, newer.last_lost_at) == (at(1), at(2))
    else:
        with pytest.raises(ValueError):
            advance_global_invalidation(marker, when, order)


def test_old_idempotent_boundary_never_rolls_back_a_later_lost_range_and_advance_cannot_predate_it():
    marker = extend_global_loss(global_loss(), at(7), at(7))
    assert advance_global_invalidation(marker, at(5), AppendOrder(5, 3)) is marker
    with pytest.raises(ValueError):
        advance_global_invalidation(marker, at(6), AppendOrder(6, 1))
    newer = advance_global_invalidation(marker, at(7), AppendOrder(7, 1))
    assert newer.invalidation_order == AppendOrder(7, 1)
    assert newer.first_lost_at == at(1)
    assert newer.last_lost_at == at(7)


def test_global_marker_validates_instants_order_and_numeric_projection_domain():
    with pytest.raises(ValueError):
        GlobalQueueLoss(at(2), at(1), at(3), AppendOrder(1, 1))
    with pytest.raises(ValueError):
        GlobalQueueLoss(at(2), at(3), at(1), AppendOrder(1, 1))
    with pytest.raises(TypeError):
        GlobalQueueLoss(at(), at(), at(), None)
    with pytest.raises(PayloadValidationError) as caught:
        GlobalQueueLoss(at(), at(), at(), AppendOrder(MAX_SAFE_INTEGER + 1, 1))
    assert caught.value.code is PayloadErrorCode.INTEGER
    for bad_marker, bad_order in ((None, AppendOrder(6, 1)), (global_loss(), None)):
        with pytest.raises(TypeError):
            advance_global_invalidation(bad_marker, at(6), bad_order)


def test_global_reserve_covers_maximum_numeric_positions_and_projections_are_immutable():
    marker = GlobalQueueLoss(at(), at(), at(), AppendOrder(MAX_SAFE_INTEGER, MAX_SAFE_INTEGER))
    payload = marker.projection()
    assert len(payload.canonical_bytes) <= GLOBAL_LOSS_RESERVE_BYTES <= 32 * 1024**2
    assert GLOBAL_LOSS_RESERVE_BYTES == MAX_PAYLOAD_BYTES
    with pytest.raises(TypeError):
        payload.value["first_lost_at"] = at(1)
    for record, field, new in (
        (binding(), "stream_ref", "e"),
        (StreamQueueLoss("s", at(), at()), "first_lost_at", at(1)),
        (marker, "invalidated_at", at(1)),
    ):
        with pytest.raises(FrozenInstanceError):
            setattr(record, field, new)
        assert not hasattr(record, "__dict__")


@settings(deadline=None)
@given(st.lists(st.tuples(st.integers(0, 100), st.integers(0, 100)), min_size=1, max_size=20))
def test_generated_stream_merge_is_commutative_idempotent_and_preserves_extent(ranges):
    markers = [StreamQueueLoss("s", at(min(a, b)), at(max(a, b))) for a, b in ranges]
    combined = markers[0]
    for marker in markers[1:]:
        assert merge_stream_losses(combined, marker) == merge_stream_losses(marker, combined)
        combined = merge_stream_losses(combined, marker)
    assert merge_stream_losses(combined, combined) == combined
    assert combined.first_lost_at == min(marker.first_lost_at for marker in markers)
    assert combined.last_lost_at == max(marker.last_lost_at for marker in markers)


@settings(deadline=None)
@given(st.lists(st.integers(0, 100), max_size=20))
def test_generated_global_loss_extension_never_moves_invalidation_or_claims_closure(times):
    marker = global_loss()
    for second in times:
        marker = extend_global_loss(marker, at(second), at(second))
    assert marker.first_lost_at == at(min([1, *times]))
    assert marker.last_lost_at == at(max([2, *times]))
    assert marker.invalidated_at == at(5)
    assert marker.invalidation_order == AppendOrder(5, 3)
    assert len(marker.projection().canonical_bytes) <= GLOBAL_LOSS_RESERVE_BYTES


def test_zone_binding_preserves_zone_id_in_its_owned_location():
    place = Location("zone", zone_id="opaque.zone")
    staged = binding(where=place)
    assert staged.where is not place
    assert staged.where == place
    assert staged.where.zone_id == "opaque.zone"
    assert fact_queue_loss(staged, item(where=place)).stream_ref == "s"


@pytest.mark.parametrize("offset,accepted", [(-1, False), (0, True), (1, True)])
def test_global_open_at_last_loss_boundary(offset, accepted):
    when = at(1, offset)
    if accepted:
        marker = open_global_loss(at(), at(1), when, AppendOrder(1, 1))
        assert marker.last_lost_at == at(1)
        assert marker.invalidated_at == when
    else:
        with pytest.raises(ValueError):
            open_global_loss(at(), at(1), when, AppendOrder(1, 1))
