"""Layer-4 impact from validated exact Layer-2 semantic input inventory."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.semantic_casa_definition_staging import (
    SemanticInputBinding,
    SemanticResolverDefinition,
)
from custom_components.heima.v3.runtime.semantic_input_consumer_impact import (
    compare_semantic_input_impacts,
    compare_semantic_layer2_input_impacts,
)
from custom_components.heima.v3.runtime.semantic_static_candidate import (
    stage_semantic_static_candidate,
)
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from tests.v3.runtime.test_registry_candidate import _definitions, _stage
from tests.v3.runtime.test_semantic_static_candidate import ROOM, VERSIONS, room, sleep

HEAT = "appliance.cooking_heat_source_active.status"


def _layer2(*, reliability=1.0, physical=True, heat=True):
    def sensor(sensor_id, fact_type, confidence=1.0):
        return SensorDefinition(
            stage_sensor_input(
                StagedSensorRead(sensor_id, StateReadBinding(f"binary_sensor.{sensor_id}")),
                stage_mapping_interpretation({"on": True}, default=False),
            ),
            ROOM,
            fact_type,
            reliability=confidence,
        )

    sensors = []
    if physical:
        sensors.append(sensor("physical", "occupancy.physical", reliability))
    if heat:
        sensors.append(sensor("status", HEAT))
    return _stage(_definitions(sensors=tuple(sensors)))


def _cooking(*, enabled=True, resolver_id="cook"):
    return SemanticResolverDefinition(
        resolver_id,
        "activity",
        ROOM,
        (("activity_id", "cooking"),),
        (SemanticInputBinding("heat_source", "layer2", HEAT, ROOM),),
        (),
        enabled,
    )


def _semantic(active, definitions):
    return stage_semantic_static_candidate(
        active, definitions, core_versions=VERSIONS, indirect_contracts=()
    )


def test_real_staged_inputs_are_retained_in_dag_order_and_disabled_excluded():
    active = _layer2()
    semantic = _semantic(
        active, (_cooking(), room(), sleep(), _cooking(enabled=False, resolver_id="disabled"))
    )
    assert tuple(
        (item.resolver_id, item.binding.origin, item.binding.fact_type, item.required_contract)
        for item in semantic.layer2_inputs
    ) == (
        ("cook", "layer2", HEAT, FactValueContract("boolean")),
        ("room", "layer2", "occupancy.physical", FactValueContract("boolean")),
    )
    assert compare_semantic_layer2_input_impacts(semantic, active, active) == ()


def test_removed_heat_source_breaks_only_cooking_and_changed_physical_is_semantic():
    active = _layer2()
    semantic = _semantic(active, (_cooking(), room(), sleep()))
    changed = _layer2(reliability=0.5, heat=False)
    entries = compare_semantic_layer2_input_impacts(semantic, active, changed)
    assert [(entry.consumer_id, entry.classification) for entry in entries] == [
        ("cook", "breaking"),
        ("room", "semantic_only"),
    ]
    assert all(entry.layer == "layer4" for entry in entries)
    assert "producer missing" in entries[0].cause
    assert "execution semantic changed" in entries[1].cause
    assert all(entry.consumer_id != "sleep" for entry in entries)


def test_missing_physical_source_breaks_room_but_not_semantic_upstream_only_sleep():
    active = _layer2()
    semantic = _semantic(active, (room(), sleep()))
    entries = compare_semantic_layer2_input_impacts(semantic, active, _layer2(physical=False))
    assert len(entries) == 1
    assert (entries[0].consumer_id, entries[0].classification) == ("room", "breaking")


def test_disabled_only_generation_has_no_layer2_consumer_impact():
    active = _layer2()
    semantic = _semantic(active, (_cooking(enabled=False),))
    assert semantic.layer2_inputs == ()
    assert compare_semantic_layer2_input_impacts(semantic, active, _layer2(heat=False)) == ()


def test_layer2_execution_change_propagates_through_room_to_sleep():
    active = _layer2()
    changed = _layer2(reliability=0.5)
    definitions = (room(), sleep())
    active_semantic = _semantic(active, definitions)
    candidate_semantic = _semantic(changed, definitions)
    assert [
        (entry.consumer_id, entry.classification)
        for entry in compare_semantic_input_impacts(
            active_semantic, candidate_semantic, active, changed
        )
    ] == [("room", "semantic_only"), ("sleep", "semantic_only")]


def test_layer2_removal_breaks_direct_resolver_and_removed_semantic_consumer():
    active = _layer2()
    changed = _layer2(physical=False)
    active_semantic = _semantic(active, (room(), sleep()))
    candidate_semantic = _semantic(changed, ())
    assert [
        (entry.consumer_id, entry.classification)
        for entry in compare_semantic_input_impacts(
            active_semantic, candidate_semantic, active, changed
        )
    ] == [("room", "breaking"), ("sleep", "breaking")]


def test_direct_edit_omits_room_but_propagates_lower_change_to_sleep():
    active = _layer2()
    changed = _layer2(reliability=0.5)
    definitions = (room(), sleep())
    entries = compare_semantic_input_impacts(
        _semantic(active, definitions),
        _semantic(changed, definitions),
        active,
        changed,
        directly_edited_ids=frozenset(("room",)),
    )
    assert [(entry.consumer_id, entry.classification) for entry in entries] == [
        ("sleep", "semantic_only")
    ]


def test_independent_lower_impacts_keep_distinct_consumers():
    active = _layer2()
    changed = _layer2(reliability=0.5, heat=False)
    active_semantic = _semantic(active, (_cooking(), room(), sleep()))
    candidate_semantic = _semantic(changed, (room(), sleep()))
    assert [
        (entry.consumer_id, entry.classification)
        for entry in compare_semantic_input_impacts(
            active_semantic, candidate_semantic, active, changed
        )
    ] == [
        ("cook", "breaking"),
        ("room", "semantic_only"),
        ("sleep", "semantic_only"),
    ]


@settings(max_examples=24, deadline=None)
@given(st.booleans(), st.booleans())
def test_generated_lower_change_and_direct_edit_propagate_independently(changed, direct_edit):
    active = _layer2()
    candidate_layer2 = _layer2(reliability=0.5 if changed else 1.0)
    definitions = (room(), sleep())
    entries = compare_semantic_input_impacts(
        _semantic(active, definitions),
        _semantic(candidate_layer2, definitions),
        active,
        candidate_layer2,
        directly_edited_ids=frozenset(("room",)) if direct_edit else frozenset(),
    )
    expected = {"sleep"} if changed else set()
    if changed and not direct_edit:
        expected.add("room")
    assert {entry.consumer_id for entry in entries} == expected


@pytest.mark.parametrize("active,candidate", [(None, None), (None, _layer2())])
def test_non_candidate_inputs_reject(active, candidate):
    with pytest.raises(TypeError):
        compare_semantic_layer2_input_impacts(active, candidate, candidate)


@settings(max_examples=24, deadline=None)
@given(st.booleans(), st.booleans())
def test_generated_heat_removal_and_physical_semantics_are_independent(heat, changed):
    active = _layer2()
    semantic = _semantic(active, (_cooking(), room(), sleep()))
    entries = compare_semantic_layer2_input_impacts(
        semantic, active, _layer2(heat=heat, reliability=0.5 if changed else 1.0)
    )
    by_id = {entry.consumer_id: entry.classification for entry in entries}
    assert ("cook" in by_id) is (not heat)
    assert ("room" in by_id) is changed
    assert "sleep" not in by_id
