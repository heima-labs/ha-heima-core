"""Layer-3 causal aggregate feature declaration staging."""

from types import MappingProxyType

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.fact_consumer_impact import ProducerValueSignature
from custom_components.heima.v3.runtime.learning_causal_aggregate_feature_staging import (
    CausalAggregateFeature,
    StagedCausalAggregateFeature,
    stage_causal_aggregate_features,
)
from custom_components.heima.v3.runtime.learning_fact_slot import FactSlot
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    StaticStateClaim,
    compose_fact_producers,
)

ROOM = Location("room", room_id="kitchen")
BOOLEAN = FactSlot("occupancy.physical", ROOM)
NUMERIC = FactSlot("temperature.indoor", ROOM)
CATEGORICAL = FactSlot("room.mode", ROOM)
EVENT = FactSlot("motion.episode", ROOM)


def _sources():
    state = (
        (BOOLEAN, "boolean", FactValueContract("boolean")),
        (NUMERIC, "numeric", FactValueContract("numeric", canonical_unit="°C")),
        (CATEGORICAL, "categorical", FactValueContract("categorical", ("away", "home"))),
    )
    producers = compose_fact_producers(
        type_claims=tuple(FactTypeClaim(slot.fact_type, kind, "state") for slot, kind, _ in state)
        + (FactTypeClaim(EVENT.fact_type, "event", "event"),),
        state_claims=tuple(
            StaticStateClaim(slot.fact_type, slot.where, kind) for slot, kind, _ in state
        ),
        event_declarations=(EventProducerDeclaration(EVENT.fact_type, ROOM, "event"),),
        room_ids=frozenset(("kitchen",)),
        zone_ids=frozenset(),
    )
    signatures = MappingProxyType(
        {
            (slot.fact_type, slot.where): ProducerValueSignature(contract, "f" * 64)
            for slot, _, contract in state
        }
    )
    return producers, signatures


def _stage(features, *, signatures=None, missing_ids=frozenset(("unknown",))):
    producers, defaults = _sources()
    return stage_causal_aggregate_features(
        features,
        producers,
        defaults if signatures is None else signatures,
        room_ids=frozenset(("kitchen",)),
        zone_ids=frozenset(),
        missing_representation_ids=missing_ids,
    )


def _feature(
    source=NUMERIC, aggregation="mean", *, name="value", seconds=300, required=True, missing=None
):
    return CausalAggregateFeature(name, source, required, missing, Window(seconds), aggregation)


def test_valid_pairings_resolve_exact_claims_and_preserve_order():
    features = (
        _feature(EVENT, "event_count", name="events"),
        _feature(BOOLEAN, "true_duration", name="on"),
        _feature(NUMERIC, "mean", name="avg"),
        _feature(NUMERIC, "minimum", name="min"),
        _feature(NUMERIC, "maximum", name="max", required=False, missing="unknown"),
    )
    staged = _stage(features)
    assert tuple(item.declaration.name for item in staged) == ("events", "on", "avg", "min", "max")
    assert tuple(item.source.owner_id for item in staged) == (
        "event",
        "boolean",
        "numeric",
        "numeric",
        "numeric",
    )
    assert staged[0].value_contract is None
    assert staged[1].value_contract == FactValueContract("boolean")
    assert staged[2].value_contract == FactValueContract("numeric", canonical_unit="°C")


@pytest.mark.parametrize(
    ("source", "aggregation", "message"),
    [
        (EVENT, "mean", "event_count"),
        (NUMERIC, "event_count", "event"),
        (BOOLEAN, "mean", "numeric"),
        (NUMERIC, "true_duration", "boolean"),
        (CATEGORICAL, "minimum", "numeric"),
        (NUMERIC, "median", "aggregation"),
        (FactSlot("motion.episode", Location("casa")), "event_count", "exact event"),
        (FactSlot("temperature.indoor", Location("casa")), "mean", "exact state"),
    ],
)
def test_invalid_pairing_or_source_rejects(source, aggregation, message):
    with pytest.raises((ValueError, TypeError), match=message):
        _stage((_feature(source, aggregation),))


def test_missing_contract_rejects_numeric_and_boolean_aggregate():
    for source, aggregation in ((NUMERIC, "mean"), (BOOLEAN, "true_duration")):
        with pytest.raises(ValueError, match="value contract"):
            _stage((_feature(source, aggregation),), signatures=MappingProxyType({}))


def test_window_and_metadata_boundaries():
    assert _stage(()) == ()
    assert len(_stage((_feature(seconds=0.001),))) == 1
    invalid = Window(1)
    object.__setattr__(invalid, "seconds", 0)
    with pytest.raises(ValueError, match="positive"):
        _stage((CausalAggregateFeature("value", NUMERIC, True, None, invalid, "mean"),))
    with pytest.raises(TypeError, match="Window"):
        _stage((CausalAggregateFeature("value", NUMERIC, True, None, 300, "mean"),))
    with pytest.raises(ValueError, match="duplicate"):
        _stage((_feature(), _feature()))
    with pytest.raises(ValueError, match="registered"):
        _stage((_feature(required=False, missing="unregistered"),))
    with pytest.raises(ValueError, match="required"):
        _stage((_feature(missing="unknown"),))
    with pytest.raises(ValueError, match="optional"):
        _stage((_feature(required=False),))


def test_result_cannot_be_directly_constructed():
    staged = _stage((_feature(),))[0]
    with pytest.raises(TypeError, match="Stage a causal aggregate"):
        StagedCausalAggregateFeature(staged.declaration, staged.source, staged.value_contract)


@settings(max_examples=25, derandomize=True)
@given(
    st.lists(
        st.text(alphabet="abc012", min_size=1, max_size=8), min_size=0, max_size=8, unique=True
    )
)
def test_property_unique_feature_names_preserve_order(names):
    staged = _stage(tuple(_feature(name=name) for name in names))
    assert tuple(item.declaration.name for item in staged) == tuple(names)
