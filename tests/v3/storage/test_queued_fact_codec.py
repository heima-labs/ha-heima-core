"""Canonical fact decoding preserves staged value shape and append identity."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.fact_sources import FactSource, UserActor
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.retry_queue_policy import queued_fact_bytes
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder
from custom_components.heima.v3.storage.queued_fact_codec import decode_queued_fact

START = datetime(2026, 10, 17, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class NamedValue:
    facet: str
    enabled: bool


def at(second):
    return format_instant(START + timedelta(seconds=second))


def fact(value=True, *, source=None):
    return build_house_fact(
        fact_type="signal",
        value=value,
        where=Location("room", room_id="living"),
        when=at(10),
        source=source
        or FactSource("sensor", "sensor.a", actor_type="heima", correlation_id="cycle-10"),
        confidence=1,
        evidence={"quality": "valid"},
    ).fact


def encoded(value=True, *, source=None):
    return queued_fact_bytes(fact(value, source=source), AppendOrder(10, 2))


def identity(_, value):
    return value


def test_primitive_and_user_provenance_round_trip_exactly():
    source = FactSource(
        "admin_command",
        "control",
        actor_type="user",
        correlation_id="request-1",
        user_actor=UserActor("resident", False),
    )
    original = fact(True, source=source)
    result = decode_queued_fact(encoded(True, source=source), value_decoder=identity)
    assert result.fact == original
    assert result.fact.how.source.user_actor == UserActor("resident", False)
    assert result.order == AppendOrder(10, 2)


def test_staged_decoder_restores_named_frozen_value():
    original = fact(NamedValue("power", True))

    def decode(fact_type, value):
        assert fact_type == "signal"
        assert type(value) is dict
        return NamedValue(value["facet"], value["enabled"])

    result = decode_queued_fact(encoded(NamedValue("power", True)), value_decoder=decode)
    assert type(result.fact.value) is NamedValue
    assert result.fact.value == original.value
    assert queued_fact_bytes(result.fact, result.order) == encoded(NamedValue("power", True))


def test_decoder_cannot_change_stored_value_or_order():
    with pytest.raises(ValueError, match="changed"):
        decode_queued_fact(encoded(True), value_decoder=lambda _type, _value: False)
    projection = {"fact": {}, "order": {"cycle_id": 10, "ordinal": 0}}
    with pytest.raises(ValueError, match="ordinals"):
        decode_queued_fact(canonical_json_bytes(projection), value_decoder=identity)


@pytest.mark.parametrize(
    "payload,exception",
    [
        (b'{"fact":1,"fact":2,"order":3}', ValueError),
        (b'{ "fact":1,"order":2}', ValueError),
        (b"not-json", ValueError),
    ],
)
def test_duplicate_noncanonical_and_invalid_json_fail_closed(payload, exception):
    with pytest.raises(exception):
        decode_queued_fact(payload, value_decoder=identity)


def test_fact_shape_and_source_fields_must_be_exact():
    original = encoded()
    import json

    projection = json.loads(original)
    projection["fact"]["how"]["source"].pop("correlation_id")
    with pytest.raises(ValueError, match="source"):
        decode_queued_fact(canonical_json_bytes(projection), value_decoder=identity)
    projection = json.loads(original)
    projection["fact"]["where"]["scope"] = "invalid"
    with pytest.raises(ValueError, match="scope"):
        decode_queued_fact(canonical_json_bytes(projection), value_decoder=identity)


def test_decoder_requires_explicit_boolean_test_mode():
    with pytest.raises(TypeError, match="boolean"):
        decode_queued_fact(encoded(), value_decoder=identity, test_mode=1)


@seed(3145)
@settings(max_examples=40)
@given(st.booleans(), st.integers(min_value=-1000, max_value=1000))
def test_property_primitive_values_round_trip_without_retimestamping(flag, number):
    value = {"enabled": flag, "level": number}
    wire = encoded(value)
    result = decode_queued_fact(wire, value_decoder=identity)
    assert queued_fact_bytes(result.fact, result.order) == wire
    assert result.fact.when == at(10)
