"""Fusion route identity tracks source selection, not measurements."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.fusion_route import fusion_route_fingerprint
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FormulaStrategy,
    FusionRule,
    PrecedenceStrategy,
    UnanimityStrategy,
)

WHERE = Location("room", room_id="living")


def _fact(name, value=1, confidence=0.7, *, source_id=None, route=None, correlation="cycle"):
    return build_house_fact(
        fact_type=name,
        value=value if confidence is not None else None,
        where=WHERE,
        when="2026-01-01T00:00:00.000000+00:00",
        source=FactSource(
            "sensor", source_id or name, route_fingerprint=route, correlation_id=correlation
        ),
        confidence=confidence,
        available=confidence is not None,
    ).fact


def _rule(strategy, *names):
    return FusionRule(
        "fusion", tuple(FactRef(name, WHERE) for name in names), strategy, "room.result", WHERE
    )


def test_route_ignores_values_confidence_time_and_correlation():
    rule = _rule(DirectStrategy(), "room.a")
    first = _fact("room.a", 1, 0.2, correlation="one")
    changed = _fact("room.a", 2, 0.9, correlation="two")
    assert fusion_route_fingerprint(rule, (first,)) == fusion_route_fingerprint(rule, (changed,))
    assert fusion_route_fingerprint(rule, (first,)) != fusion_route_fingerprint(
        rule, (_fact("room.a", source_id="other"),)
    )
    assert fusion_route_fingerprint(rule, (first,)) != fusion_route_fingerprint(
        rule, (_fact("room.a", route="upstream"),)
    )


def test_precedence_tracks_only_selected_source_and_availability():
    rule = _rule(PrecedenceStrategy(), "room.a", "room.b")
    first = (_fact("room.a"), _fact("room.b"))
    assert fusion_route_fingerprint(rule, first) == fusion_route_fingerprint(
        rule, (_fact("room.a"), _fact("room.b", source_id="new"))
    )
    fallback = (_fact("room.a", confidence=None), _fact("room.b"))
    assert fusion_route_fingerprint(rule, first) != fusion_route_fingerprint(rule, fallback)
    assert fusion_route_fingerprint(rule, fallback) != fusion_route_fingerprint(
        rule, (_fact("room.a", confidence=None), _fact("room.b", confidence=None))
    )


def test_combining_routes_sort_by_ref_and_change_with_considered_set():
    first = _rule(UnanimityStrategy(1), "room.a", "room.b")
    reversed_rule = _rule(UnanimityStrategy(1), "room.b", "room.a")
    facts = (_fact("room.a"), _fact("room.b"))
    assert fusion_route_fingerprint(first, facts) == fusion_route_fingerprint(
        reversed_rule, tuple(reversed(facts))
    )
    assert fusion_route_fingerprint(first, facts) != fusion_route_fingerprint(
        first, (_fact("room.a"), _fact("room.b", confidence=None))
    )


def test_formula_route_contains_only_available_refs_with_previous_flag():
    current = FactRef("room.a", WHERE)
    previous = FactRef("room.result", WHERE, True)
    rule = FusionRule(
        "fusion", (current, previous), FormulaStrategy("core.memory"), "room.result", WHERE
    )
    all_available = (_fact("room.a"), _fact("room.result"))
    missing_memory = (_fact("room.a"), _fact("room.result", confidence=None))
    assert fusion_route_fingerprint(rule, all_available) != fusion_route_fingerprint(
        rule, missing_memory
    )


def test_route_rejects_misaligned_sequence():
    rule = _rule(DirectStrategy(), "room.a")
    with pytest.raises(ValueError, match="staged input sequence"):
        fusion_route_fingerprint(rule, ())
    with pytest.raises(ValueError, match="staged FactRef"):
        fusion_route_fingerprint(rule, (_fact("room.b"),))


@settings(max_examples=20)
@given(st.integers(min_value=-1000, max_value=1000))
def test_property_input_value_does_not_change_route(value):
    rule = _rule(DirectStrategy(), "room.a")
    assert fusion_route_fingerprint(rule, (_fact("room.a", value),)) == fusion_route_fingerprint(
        rule, (_fact("room.a", 0),)
    )
