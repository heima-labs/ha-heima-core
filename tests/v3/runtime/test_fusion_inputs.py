"""Fusion reads current facts and sealed self-memory in declared positions."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.fusion_inputs import resolve_fusion_inputs
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FormulaStrategy,
    FusionRule,
)

WHERE = Location("casa")
WHEN = "2026-10-23T12:00:00.000000+00:00"
CURRENT = FactRef("sensor.value", WHERE)
MEMORY = FactRef("derived.value", WHERE, True)


def _fact(ref, *, value=None, available=True):
    return build_house_fact(
        fact_type=ref.fact_type,
        where=ref.where,
        when=WHEN,
        source=FactSource("analyzer", "source", correlation_id="cycle"),
        value=value if available else None,
        confidence=0.8 if available else None,
        available=available,
    ).fact


def _rule(*refs):
    return FusionRule("formula", refs, FormulaStrategy("core.memory"), MEMORY.fact_type, WHERE)


def test_current_and_previous_reads_keep_positions_and_never_cross_views():
    rule = _rule(CURRENT, MEMORY)
    current, previous = _fact(CURRENT, value=4), _fact(MEMORY, value=3)
    calls = []

    def read_current(ref):
        calls.append(("current", ref))
        return current

    def read_previous(ref):
        calls.append(("previous", ref))
        return previous

    result = resolve_fusion_inputs(
        rule,
        read_current=read_current,
        read_previous=read_previous,
        unavailable=lambda _ref: pytest.fail("No input is absent"),
    )
    assert result == (current, previous)
    assert calls == [("current", CURRENT), ("previous", MEMORY)]


@pytest.mark.parametrize("missing", [CURRENT, MEMORY])
def test_absent_input_is_unavailable_in_its_original_position(missing):
    rule = _rule(CURRENT, MEMORY)
    fresh = _fact(CURRENT, value=4)
    prior = _fact(MEMORY, value=3)
    fallbacks = []

    def unavailable(ref):
        fallbacks.append(ref)
        return _fact(ref, available=False)

    result = resolve_fusion_inputs(
        rule,
        read_current=lambda _ref: None if missing == CURRENT else fresh,
        read_previous=lambda _ref: None if missing == MEMORY else prior,
        unavailable=unavailable,
    )
    assert fallbacks == [missing]
    assert len(result) == 2
    assert result[0].how.available is (missing != CURRENT)
    assert result[1].how.available is (missing != MEMORY)


def test_missing_fallback_and_resolved_fact_must_match_the_claim():
    rule = _rule(CURRENT)
    for fallback in (_fact(CURRENT), _fact(MEMORY, available=False), object()):
        with pytest.raises(ValueError, match="unavailable|staged FactRef"):
            resolve_fusion_inputs(
                rule,
                read_current=lambda _ref: None,
                read_previous=lambda _ref: None,
                unavailable=lambda _ref: fallback,
            )
    with pytest.raises(ValueError, match="staged FactRef"):
        resolve_fusion_inputs(
            rule,
            read_current=lambda _ref: _fact(MEMORY),
            read_previous=lambda _ref: None,
            unavailable=lambda _ref: pytest.fail("No fallback expected"),
        )


def test_temporal_nonself_or_nonformula_reference_is_rejected():
    wrong = FactRef(CURRENT.fact_type, WHERE, True)
    for rule in (
        FusionRule("wrong", (wrong,), FormulaStrategy("core.memory"), MEMORY.fact_type, WHERE),
        FusionRule("wrong", (MEMORY,), DirectStrategy(), MEMORY.fact_type, WHERE),
    ):
        with pytest.raises(ValueError, match="exact formula self-memory"):
            resolve_fusion_inputs(
                rule,
                read_current=lambda _ref: None,
                read_previous=lambda _ref: None,
                unavailable=lambda ref: _fact(ref, available=False),
            )


@settings(max_examples=20)
@given(st.booleans(), st.booleans())
def test_property_absence_never_changes_arity_or_ref_order(current_available, memory_available):
    rule = _rule(CURRENT, MEMORY)
    result = resolve_fusion_inputs(
        rule,
        read_current=lambda ref: _fact(ref, value=1) if current_available else None,
        read_previous=lambda ref: _fact(ref, value=2) if memory_available else None,
        unavailable=lambda ref: _fact(ref, available=False),
    )
    assert tuple((fact.fact_type, fact.how.available) for fact in result) == (
        (CURRENT.fact_type, current_available),
        (MEMORY.fact_type, memory_available),
    )
