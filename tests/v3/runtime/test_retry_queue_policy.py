"""L0 §4.6: exact capacity, canonical bytes and overflow priority partition."""

import json
from dataclasses import FrozenInstanceError, fields, replace
from fractions import Fraction

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_state import fact_identity_key
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.retry_queue_policy import (
    RetryEvictionCandidate,
    RetryEvictionPriority,
    RetryQueueBudget,
    queued_fact_bytes,
    retry_eviction_priority,
    retry_queue_budget,
)
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder

FLOOR = 33_554_432
THRESHOLD = 671_088_640
WHEN = EvidenceInstant("2026-10-16T12:00:00.000000+00:00")
SOURCE = FactSource("sensor", "sensor.a", None, None, None, "heima", "origin")


def fact(value=0, room="a", **overrides):
    args = dict(
        fact_type="signal",
        where=Location("room", room_id=room),
        value=value,
        when=WHEN,
        source=SOURCE,
        confidence=1,
    )
    args.update(overrides)
    return build_house_fact(**args).fact


def key(room="a"):
    return fact_identity_key(fact(room=room))


def item(ordinal, kind="state", room="a", cycle=1):
    return RetryEvictionCandidate(
        AppendOrder(cycle, ordinal), kind, key(room) if kind == "state" else None
    )


@pytest.mark.parametrize(
    "limit,capacity,source",
    [
        (None, FLOOR, "floor"),
        (1, FLOOR, "floor"),
        (THRESHOLD - 1, FLOOR, "floor"),
        (THRESHOLD, FLOOR, "floor"),
        (THRESHOLD + 1, FLOOR, "memory_limit"),
        (THRESHOLD + 19, FLOOR, "memory_limit"),
        (THRESHOLD + 20, FLOOR + 1, "memory_limit"),
        (1024**3, 53_687_091, "memory_limit"),
        (8 * 1024**3, 429_496_729, "memory_limit"),
    ],
)
def test_budget_decision_table_and_indivisible_byte_boundaries(limit, capacity, source):
    result = retry_queue_budget(limit)
    assert result == RetryQueueBudget(capacity, source)


@pytest.mark.parametrize(
    "limit,error",
    [
        (0, ValueError),
        (-1, ValueError),
        (True, TypeError),
        (False, TypeError),
        (1.0, TypeError),
        (float("inf"), TypeError),
        ("1024", TypeError),
    ],
)
def test_invalid_explicit_limits_do_not_turn_into_guessed_memory(limit, error):
    with pytest.raises(error):
        retry_queue_budget(limit)


def test_budget_results_are_stateless_and_do_not_mutate_prior_publication():
    large = retry_queue_budget(8 * 1024**3)
    smaller = retry_queue_budget(None)
    assert smaller.capacity_bytes == FLOOR
    assert large.capacity_bytes == 429_496_729
    assert retry_queue_budget(8 * 1024**3) == large


def test_canonical_queue_envelope_contains_full_fact_and_order_without_changing_fact():
    original = fact({"test": "città 🌡", "list": [1, True, None]})
    order = AppendOrder(2, 3)
    encoded = queued_fact_bytes(original, order)
    decoded = json.loads(encoded)
    assert set(decoded) == {"fact", "order"}
    assert decoded["order"] == {"cycle_id": 2, "ordinal": 3}
    assert set(decoded["fact"]) == {"fact_type", "value", "where", "when", "how"}
    assert decoded["fact"]["value"] == {"test": "città 🌡", "list": [1, True, None]}
    assert decoded["fact"]["how"]["source"]["correlation_id"] == "origin"
    assert encoded == canonical_json_bytes(decoded)
    assert len(encoded) > len(encoded.decode("utf8"))
    assert queued_fact_bytes(original, AppendOrder(2, 4)) != encoded
    assert (
        queued_fact_bytes(
            fact(
                {"test": "città 🌡", "list": [1, True, None]},
                source=replace(SOURCE, correlation_id="new"),
            ),
            order,
        )
        != encoded
    )
    assert [field.name for field in fields(original)] == [
        "fact_type",
        "value",
        "where",
        "when",
        "how",
    ]


@pytest.mark.parametrize("bad_fact,bad_order", [(None, AppendOrder(1, 1)), (fact(), None)])
def test_queue_accounting_rejects_non_fact_or_non_order(bad_fact, bad_order):
    with pytest.raises(TypeError):
        queued_fact_bytes(bad_fact, bad_order)


@pytest.mark.parametrize(
    "candidates,superseded,events,protected",
    [
        ((), (), (), ()),
        ((item(1),), (), (), (1,)),
        ((item(1), item(2), item(3)), (1, 2), (), (3,)),
        ((item(1), item(2, room="b")), (), (), (1, 2)),
        ((item(1, "event"), item(2, "event")), (), (1, 2), ()),
        ((item(1, "boundary"), item(2, "boundary")), (), (), (1, 2)),
        (
            (
                item(1),
                item(2, "event"),
                item(3, "boundary"),
                item(4),
                item(5, "event"),
                item(6, room="b"),
            ),
            (1,),
            (2, 5),
            (3, 4, 6),
        ),
    ],
)
def test_priority_decision_table(candidates, superseded, events, protected):
    result = retry_eviction_priority(candidates)
    assert tuple(order.ordinal for order in result.superseded_states) == superseded
    assert tuple(order.ordinal for order in result.events) == events
    assert tuple(order.ordinal for order in result.protected) == protected


def test_state_keys_use_what_where_and_superseded_order_is_global_fifo():
    other_type = fact_identity_key(fact(fact_type="other"))
    candidates = (
        item(1, room="a"),
        item(2, room="b"),
        item(3, room="a"),
        RetryEvictionCandidate(AppendOrder(1, 4), "state", other_type),
        item(5, room="b"),
        item(1, room="a", cycle=3),
    )
    result = retry_eviction_priority(candidates)
    assert result.superseded_states == (AppendOrder(1, 1), AppendOrder(1, 2), AppendOrder(1, 3))
    assert result.protected == (AppendOrder(1, 4), AppendOrder(1, 5), AppendOrder(3, 1))
    assert len(candidates) == 6


@pytest.mark.parametrize(
    "kind,state_key,error",
    [
        ("state", None, TypeError),
        ("state", "bad", TypeError),
        ("event", key(), ValueError),
        ("boundary", key(), ValueError),
        ("unknown", None, ValueError),
        (1, None, TypeError),
    ],
)
def test_candidate_kind_and_state_key_validation(kind, state_key, error):
    with pytest.raises(error):
        RetryEvictionCandidate(AppendOrder(1, 1), kind, state_key)


def test_candidate_order_is_required():
    with pytest.raises(TypeError):
        RetryEvictionCandidate(None, "event")


@pytest.mark.parametrize(
    "candidates,error",
    [
        ([], TypeError),
        ((None,), TypeError),
        ((item(1), item(1, "event")), ValueError),
        ((item(2), item(1)), ValueError),
        ((item(2, cycle=2), item(3, cycle=1)), ValueError),
    ],
)
def test_selection_rejects_unordered_duplicate_or_mutable_candidates(candidates, error):
    with pytest.raises(error):
        retry_eviction_priority(candidates)


def test_records_are_frozen_and_slotted_and_plan_contains_only_order_references():
    budget = retry_queue_budget(None)
    candidate = item(1)
    priority = retry_eviction_priority((candidate,))
    for record, name, replacement in (
        (budget, "capacity_bytes", 1),
        (candidate, "kind", "event"),
        (priority, "protected", ()),
    ):
        with pytest.raises(FrozenInstanceError):
            setattr(record, name, replacement)
        assert not hasattr(record, "__dict__")
    assert priority == RetryEvictionPriority((), (), (candidate.order,))
    assert priority.protected[0] is candidate.order


@settings(deadline=None)
@given(st.integers(min_value=1, max_value=10**20))
def test_generated_budget_obeys_exact_formula_and_maximal_whole_byte_capacity(limit):
    result = retry_queue_budget(limit)
    exact = max(FLOOR, Fraction(limit, 20))
    assert result.capacity_bytes <= exact < result.capacity_bytes + 1
    assert result.source == ("memory_limit" if Fraction(limit, 20) > FLOOR else "floor")


@settings(deadline=None)
@given(
    st.lists(
        st.tuples(
            st.sampled_from(["state", "event", "boundary"]), st.sampled_from(["a", "b", "c"])
        ),
        max_size=50,
    )
)
def test_generated_partition_preserves_every_reference_latest_states_and_fifo(specifications):
    candidates = tuple(item(i, kind, room) for i, (kind, room) in enumerate(specifications, 1))
    result = retry_eviction_priority(candidates)
    tiers = (result.superseded_states, result.events, result.protected)
    all_orders = [order for tier in tiers for order in tier]
    assert sorted(order.ordinal for order in all_orders) == list(range(1, len(candidates) + 1))
    for tier in tiers:
        assert list(tier) == sorted(tier, key=lambda order: order.ordinal)
    for candidate in candidates:
        if candidate.kind == "state":
            # Inspect the original sequence for a later same-key assertion.
            later = any(
                other.kind == "state" and other.state_key == candidate.state_key
                for other in candidates[candidate.order.ordinal :]
            )
            assert (candidate.order in result.superseded_states) is later
            assert (candidate.order in result.protected) is (not later)
        elif candidate.kind == "event":
            assert candidate.order in result.events
        else:
            assert candidate.order in result.protected


@settings(deadline=None)
@given(st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=50))
def test_generated_utf8_bytes_round_trip_full_canonical_envelope(text):
    original = fact({"text": text})
    encoded = queued_fact_bytes(original, AppendOrder(9, 12))
    decoded = json.loads(encoded)
    assert decoded["fact"]["value"]["text"] == text
    assert canonical_json_bytes(decoded) == encoded
