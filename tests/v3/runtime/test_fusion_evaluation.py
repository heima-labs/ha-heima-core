"""Generic Fusion availability, voting and confidence semantics."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.fusion_evaluation import evaluate_generic_fusion
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FormulaStrategy,
    FusionRule,
    PrecedenceStrategy,
    UnanimityStrategy,
    WeightedQuorumStrategy,
)

WHERE = Location("room", room_id="living")


def _fact(name, value, confidence=0.7):
    return build_house_fact(
        fact_type=name,
        value=value,
        where=WHERE,
        when="2026-01-01T00:00:00.000000+00:00",
        source=FactSource("sensor", name, correlation_id="cycle"),
        confidence=confidence,
        available=confidence is not None,
    ).fact


def _rule(strategy, *names):
    return FusionRule(
        "fusion",
        tuple(FactRef(name, WHERE) for name in names),
        strategy,
        "room.result",
        WHERE,
    )


def test_direct_and_precedence_inherit_first_available_value_and_confidence():
    direct = _rule(DirectStrategy(), "room.a")
    assert evaluate_generic_fusion(direct, (_fact("room.a", "open", 0.3),)).confidence == 0.3
    assert not evaluate_generic_fusion(direct, (_fact("room.a", None, None),)).available
    precedence = _rule(PrecedenceStrategy(), "room.a", "room.b")
    result = evaluate_generic_fusion(
        precedence, (_fact("room.a", None, None), _fact("room.b", "closed", 0.6))
    )
    assert (result.value, result.confidence) == ("closed", 0.6)


def test_unanimity_excludes_unavailable_and_uses_directional_confidence():
    rule = _rule(UnanimityStrategy(2), "room.a", "room.b", "room.c")
    true = evaluate_generic_fusion(
        rule, (_fact("room.a", True, 0.9), _fact("room.b", True, 0.4), _fact("room.c", None, None))
    )
    assert (true.value, true.confidence) == (True, 0.4)
    false = evaluate_generic_fusion(
        rule, (_fact("room.a", False, 0.3), _fact("room.b", False, 0.8), _fact("room.c", True, 0.9))
    )
    assert (false.value, false.confidence) == (False, 0.8)
    assert not evaluate_generic_fusion(
        rule, (_fact("room.a", True), _fact("room.b", None, None), _fact("room.c", None, None))
    ).available


def test_weighted_quorum_absolute_bar_and_available_weight_floor():
    a, b, c = (FactRef(name, WHERE) for name in ("room.a", "room.b", "room.c"))
    rule = FusionRule(
        "fusion",
        (a, b, c),
        WeightedQuorumStrategy({a: 2.0}, threshold=3.0),
        "room.result",
        WHERE,
    )
    assert (
        evaluate_generic_fusion(
            rule, (_fact("room.a", True), _fact("room.b", True), _fact("room.c", None, None))
        ).confidence
        == 1.0
    )
    near = evaluate_generic_fusion(
        rule, (_fact("room.a", True), _fact("room.b", None, None), _fact("room.c", None, None))
    )
    assert (near.value, near.confidence) == (False, 0.0)
    floor = FusionRule(
        "fusion",
        (a, b, c),
        WeightedQuorumStrategy({a: 2.0}, threshold=3.0, min_available_weight=3.0),
        "room.result",
        WHERE,
    )
    assert not evaluate_generic_fusion(
        floor, (_fact("room.a", True), _fact("room.b", None, None), _fact("room.c", None, None))
    ).available


def test_vote_non_boolean_is_contract_violation_but_unavailable_is_not():
    rule = _rule(UnanimityStrategy(1), "room.a", "room.b")
    result = evaluate_generic_fusion(rule, (_fact("room.a", True), _fact("room.b", "unknown")))
    assert not result.available and result.contract_violation
    assert not evaluate_generic_fusion(
        rule, (_fact("room.a", None, None), _fact("room.b", None, None))
    ).contract_violation


def test_input_alignment_and_formula_dispatch_are_explicit():
    rule = _rule(DirectStrategy(), "room.a")
    with pytest.raises(ValueError, match="staged input sequence"):
        evaluate_generic_fusion(rule, ())
    with pytest.raises(ValueError, match="staged FactRef"):
        evaluate_generic_fusion(rule, (_fact("room.b", True),))
    with pytest.raises(TypeError, match="registered core"):
        evaluate_generic_fusion(_rule(FormulaStrategy("x"), "room.a"), (_fact("room.a", True),))


@settings(max_examples=30)
@given(st.lists(st.booleans(), min_size=1, max_size=6))
def test_property_unanimity_value_tracks_all_available_votes(votes):
    names = tuple(f"room.v{index}" for index in range(len(votes)))
    rule = _rule(UnanimityStrategy(1), *names)
    result = evaluate_generic_fusion(
        rule, tuple(_fact(name, vote, 0.5) for name, vote in zip(names, votes, strict=True))
    )
    assert result.value is all(votes)
    assert result.confidence == 0.5
