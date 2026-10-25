"""Aggregate exact source impacts for one declared consumer inventory."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.fact_consumer_impact import (
    FactConsumerBinding,
    ProducerValueSignature,
)
from custom_components.heima.v3.runtime.fact_consumer_inventory import (
    aggregate_fact_consumer_impacts,
)

BOOLEAN = FactValueContract("boolean")
NUMERIC = FactValueContract("numeric", canonical_unit="°C")
SOURCE_A = ("presence.household", Location("casa"))
SOURCE_B = ("temperature", Location("room", room_id="kitchen"))
ACTIVE = {
    SOURCE_A: ProducerValueSignature(BOOLEAN, "v1"),
    SOURCE_B: ProducerValueSignature(NUMERIC, "v1"),
}
BINDINGS = (
    FactConsumerBinding("layer5", "reaction.a", SOURCE_A, BOOLEAN),
    FactConsumerBinding("layer5", "reaction.a", SOURCE_B, NUMERIC),
)


@pytest.mark.parametrize(
    ("candidate", "classification", "cause_parts"),
    [
        (ACTIVE, None, ()),
        ({SOURCE_A: ACTIVE[SOURCE_A]}, "breaking", ("producer missing: temperature",)),
        (
            {SOURCE_A: ProducerValueSignature(BOOLEAN, "v2"), SOURCE_B: ACTIVE[SOURCE_B]},
            "semantic_only",
            ("execution semantic changed: presence.household",),
        ),
        (
            {
                SOURCE_A: ProducerValueSignature(NUMERIC, "v2"),
                SOURCE_B: ProducerValueSignature(NUMERIC, "v2"),
            },
            "breaking",
            (
                "value contract changed: presence.household",
                "execution semantic changed: temperature",
            ),
        ),
    ],
)
def test_per_consumer_decision_table(candidate, classification, cause_parts):
    entries = aggregate_fact_consumer_impacts(BINDINGS, ACTIVE, candidate)
    assert entries == aggregate_fact_consumer_impacts(BINDINGS[::-1], ACTIVE, candidate)
    if classification is None:
        assert entries == ()
    else:
        assert len(entries) == 1
        assert (entries[0].layer, entries[0].consumer_id, entries[0].classification) == (
            "layer5",
            "reaction.a",
            classification,
        )
        assert all(part in entries[0].cause for part in cause_parts)


def test_distinct_consumers_are_sorted_and_duplicate_source_binding_rejects():
    second = FactConsumerBinding("layer3", "learner", SOURCE_A, BOOLEAN)
    entries = aggregate_fact_consumer_impacts(
        (*BINDINGS, second), ACTIVE, {SOURCE_B: ACTIVE[SOURCE_B]}
    )
    assert [(entry.layer, entry.consumer_id) for entry in entries] == [
        ("layer3", "learner"),
        ("layer5", "reaction.a"),
    ]
    with pytest.raises(ValueError, match="repeats an exact source"):
        aggregate_fact_consumer_impacts((*BINDINGS, BINDINGS[0]), ACTIVE, {})


def test_active_inventory_must_resolve_every_binding_and_match_contract():
    with pytest.raises(ValueError, match="active producer missing"):
        aggregate_fact_consumer_impacts(BINDINGS, {SOURCE_A: ACTIVE[SOURCE_A]}, {})
    with pytest.raises(ValueError, match="active contract"):
        aggregate_fact_consumer_impacts(
            BINDINGS,
            {SOURCE_A: ProducerValueSignature(NUMERIC, "v1"), SOURCE_B: ACTIVE[SOURCE_B]},
            {},
        )


def test_empty_inventory_and_single_binding_boundaries():
    assert aggregate_fact_consumer_impacts((), ACTIVE, {}) == ()
    assert aggregate_fact_consumer_impacts((BINDINGS[0],), ACTIVE, {})[0].cause == (
        "producer missing: presence.household at ('casa',)"
    )


def test_explicit_source_impact_keeps_contract_change_priority():
    unchanged = aggregate_fact_consumer_impacts(
        (BINDINGS[0],), ACTIVE, ACTIVE, impacted_source_keys=frozenset((SOURCE_A,))
    )
    assert len(unchanged) == 1
    assert unchanged[0].classification == "semantic_only"
    assert "upstream execution semantic changed" in unchanged[0].cause
    changed = aggregate_fact_consumer_impacts(
        (BINDINGS[0],),
        ACTIVE,
        {SOURCE_A: ProducerValueSignature(NUMERIC, "v1")},
        impacted_source_keys=frozenset((SOURCE_A,)),
    )
    assert changed[0].classification == "breaking"
    assert "value contract changed" in changed[0].cause


@settings(max_examples=35, derandomize=True)
@given(
    st.lists(
        st.text(alphabet="abc012", min_size=1, max_size=8), min_size=1, max_size=9, unique=True
    )
)
def test_property_permutation_does_not_change_canonical_entries(ids):
    bindings = tuple(FactConsumerBinding("layer4", name, SOURCE_A, BOOLEAN) for name in ids)
    candidate = {SOURCE_A: ProducerValueSignature(BOOLEAN, "v2")}
    expected = aggregate_fact_consumer_impacts(bindings, ACTIVE, candidate)
    assert expected == aggregate_fact_consumer_impacts(bindings[::-1], ACTIVE, candidate)
    assert len(expected) == len(ids)
    assert all(entry.classification == "semantic_only" for entry in expected)
