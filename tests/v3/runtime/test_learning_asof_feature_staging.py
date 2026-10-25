"""Common staging prerequisite for named state as-of features."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.learning_asof_feature_staging import (
    AsOfStateFeature,
    StagedAsOfStateFeature,
    stage_asof_state_features,
)
from custom_components.heima.v3.runtime.learning_fact_slot import FactSlot
from custom_components.heima.v3.runtime.producer_staging import (
    StaticStateClaim,
    compose_fact_producers,
)

ROOM = Location("room", room_id="kitchen")
STATE = FactSlot("temperature.indoor", ROOM)
EVENT = FactSlot("motion.episode", ROOM)


def _producers():
    return compose_fact_producers(
        type_claims=(
            FactTypeClaim("temperature.indoor", "sensor.temp", "state"),
            FactTypeClaim("motion.episode", "semantic.motion", "event"),
        ),
        state_claims=(StaticStateClaim("temperature.indoor", ROOM, "sensor.temp"),),
        room_ids=frozenset(("kitchen",)),
        zone_ids=frozenset(),
    )


def _stage(features, *, registered=frozenset(("unknown",))):
    return stage_asof_state_features(
        features,
        _producers(),
        room_ids=frozenset(("kitchen",)),
        zone_ids=frozenset(),
        missing_representation_ids=registered,
    )


def test_required_and_optional_state_features_stage_with_exact_owner():
    required = AsOfStateFeature("temperature", STATE, True, None)
    optional = AsOfStateFeature("weather", STATE, False, "unknown")
    staged = _stage((required, optional))
    assert [feature.declaration.name for feature in staged] == ["temperature", "weather"]
    assert all(feature.source.owner_id == "sensor.temp" for feature in staged)
    assert staged[1].declaration.missing_representation_id == "unknown"


def test_staged_feature_cannot_be_constructed_without_common_validation():
    feature = AsOfStateFeature("temp", STATE, True, "invalid")
    resolved = _stage((AsOfStateFeature("temp", STATE, True, None),))[0].source
    with pytest.raises(TypeError, match="Stage an as-of state feature"):
        StagedAsOfStateFeature(feature, resolved)


@pytest.mark.parametrize(
    ("feature", "message"),
    [
        (AsOfStateFeature("", STATE, True, None), "name"),
        (AsOfStateFeature("temp", STATE, True, "unknown"), "required"),
        (AsOfStateFeature("temp", STATE, False, None), "optional"),
        (AsOfStateFeature("temp", STATE, False, "unregistered"), "registered"),
        (AsOfStateFeature("temp", EVENT, True, None), "kind"),
        (
            AsOfStateFeature("temp", FactSlot("temperature.indoor", Location("casa")), True, None),
            "exact state",
        ),
    ],
)
def test_invalid_common_feature_declarations_reject(feature, message):
    with pytest.raises(ValueError, match=message):
        _stage((feature,))


def test_empty_and_duplicate_feature_boundaries():
    assert _stage(()) == ()
    feature = AsOfStateFeature("temp", STATE, True, None)
    assert len(_stage((feature,))) == 1
    with pytest.raises(ValueError, match="duplicate"):
        _stage((feature, feature))


@pytest.mark.parametrize(
    ("feature", "error", "message"),
    [
        (AsOfStateFeature(7, STATE, True, None), TypeError, "name"),
        (AsOfStateFeature("temp", STATE, 1, None), TypeError, "requiredness"),
        (AsOfStateFeature("temp", STATE, False, 3), TypeError, "representation id"),
    ],
)
def test_primitive_metadata_rejects_wrong_types(feature, error, message):
    with pytest.raises(error, match=message):
        _stage((feature,))


def test_missing_representation_registry_must_be_frozen_and_valid():
    with pytest.raises(TypeError, match="immutable registry"):
        _stage((), registered={"unknown"})
    with pytest.raises(ValueError, match="nonempty"):
        _stage((), registered=frozenset(("",)))


@settings(max_examples=25, derandomize=True)
@given(
    st.lists(
        st.text(alphabet="abc012", min_size=1, max_size=8), min_size=0, max_size=8, unique=True
    )
)
def test_property_unique_names_preserve_declared_feature_order(names):
    features = tuple(AsOfStateFeature(name, STATE, True, None) for name in names)
    staged = _stage(features)
    assert tuple(item.declaration.name for item in staged) == tuple(names)
    assert len(staged) == len(names)
