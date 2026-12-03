"""Goal needs follow the registered translation, catalog and Room evidence."""

from copy import deepcopy
from dataclasses import replace

import pytest

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime import goal_device_needs
from custom_components.heima.v3.runtime.actuator_staging import (
    ActuatorChannel,
    ActuatorDefinition,
)
from custom_components.heima.v3.runtime.change_set_staging import decode_change_set
from custom_components.heima.v3.runtime.configuration_suggestions import (
    SuggestionGeneration,
    compute_configuration_suggestions,
)
from custom_components.heima.v3.runtime.goal_device_needs import derive_goal_device_needs
from custom_components.heima.v3.runtime.light_state_translation import (
    core_translation_pairs,
    translate_light_state,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.suggestion_snapshot import (
    AreaSnapshot,
    DeviceSnapshot,
    EntitySnapshot,
    SuggestionHASnapshot,
)
from tests.v3.support.first_start_builders import routine_change_set


def _snapshot(*entities, devices=()):
    return SuggestionHASnapshot(
        (AreaSnapshot("kitchen", "Kitchen", None, frozenset()),),
        (),
        (),
        tuple(devices),
        tuple(entities),
        (),
        (),
    )


def _entity(entity_id, domain, *, device_class=None, suggestible=True):
    return EntitySnapshot(entity_id, domain, device_class, None, None, None, "kitchen", suggestible)


def _needs(generation, snapshot, room_id="cucina", edits=()):
    suggestions = compute_configuration_suggestions(generation, snapshot)
    return derive_goal_device_needs(generation, edits, suggestions, snapshot, room_id)


@pytest.mark.spec("CA4-229/S2")
def test_light_goal_uses_only_current_room_offers():
    generation = SuggestionGeneration(rooms=(Room("cucina", "kitchen", None, 0),))
    snapshot = _snapshot(
        _entity("light.one", "light"),
        _entity("light.two", "light"),
        _entity("binary_sensor.motion", "binary_sensor", device_class="motion"),
        _entity("sensor.illuminance", "sensor", device_class="illuminance"),
        _entity("sensor.temperature", "sensor", device_class="temperature"),
    )
    goals, staged = _needs(generation, snapshot)
    assert staged == []
    assert [goal["reaction_descriptor_id"] for goal in goals] == ["routine.actuation_bundle"]
    assert goals[0]["version"] == "1"
    assert goals[0]["label_key"] == "reaction_descriptor.routine.actuation_bundle.label"
    need = goals[0]["needs"][0]
    assert need == {
        "kind": "channel",
        "met": False,
        "suggestion_keys": [
            {"source": "actuator_entity", "source_id": "light.one:ha_light_v1"},
            {"source": "actuator_entity", "source_id": "light.two:ha_light_v1"},
        ],
        "template_ids": [],
        "actuation_adapter_ids": ["ha_light_v1", "ha_switch_v1"],
    }
    vanished, _ = _needs(generation, _snapshot(_entity("sensor.temperature", "sensor")))
    assert vanished == []


@pytest.mark.spec("CA4-229/S9")
def test_temperature_suggestion_without_registered_goal():
    generation = SuggestionGeneration(rooms=(Room("cucina", "kitchen", None, 0),))
    snapshot = _snapshot(
        EntitySnapshot(
            "sensor.temperature", "sensor", "temperature", "measurement", "°C", None, "kitchen"
        )
    )
    suggestions = compute_configuration_suggestions(generation, snapshot)
    assert len(suggestions) == 1
    assert suggestions[0].key.source == "discovery_entity"
    assert suggestions[0].room_id == "cucina"
    assert suggestions[0].template_id == "layer2.environmental.temperature"
    assert _needs(generation, snapshot) == ([], [])


@pytest.mark.spec("CA4-229/S14")
def test_vanished_light_is_removed_from_pending_need():
    edits = decode_change_set(routine_change_set()).layer5_edits
    generation = SuggestionGeneration(rooms=(Room("living", "kitchen", None, 0),))
    available = _needs(generation, _snapshot(_entity("light.one", "light")), "living", edits)
    vanished = _needs(generation, _snapshot(), "living", edits)
    assert available[1][0]["needs"][0]["suggestion_keys"] == [
        {"source": "actuator_entity", "source_id": "light.one:ha_light_v1"}
    ]
    assert vanished[1][0]["needs"][0]["suggestion_keys"] == []
    assert vanished[1][0]["needs"][0]["met"] is False


def test_review_required_switch_and_empty_room():
    generation = SuggestionGeneration(rooms=(Room("cucina", "kitchen", None, 0),))
    goals, _ = _needs(generation, _snapshot(_entity("switch.one", "switch")))
    assert goals[0]["needs"][0]["template_ids"] == ["layer2.channel.ha_switch_v1"]
    assert goals[0]["needs"][0]["suggestion_keys"] == []
    for snapshot in (
        _snapshot(_entity("switch.one", "switch", suggestible=False)),
        _snapshot(_entity("sensor.temperature", "sensor")),
    ):
        assert _needs(generation, snapshot)[0] == []


def test_channel_met_requires_matching_room_and_registered_pair():
    room = Room("cucina", "kitchen", None, 0)
    actuator = ActuatorDefinition(
        "lamp",
        "light.lamp",
        Location("room", room_id="cucina"),
        channels=(ActuatorChannel("on_off", "light", "light_state_v1", "ha_light_v1"),),
    )
    snapshot = _snapshot()
    assert (
        _needs(SuggestionGeneration(rooms=(room,), actuators=(actuator,)), snapshot)[0][0]["needs"][
            0
        ]["met"]
        is True
    )
    assert (
        _needs(
            SuggestionGeneration(
                rooms=(room,),
                actuators=(replace(actuator, where=Location("room", room_id="other")),),
            ),
            snapshot,
        )[0]
        == []
    )
    assert (
        _needs(
            SuggestionGeneration(
                rooms=(room,),
                actuators=(
                    replace(
                        actuator,
                        channels=(ActuatorChannel("on_off", "other", "other_v1", "other_v1"),),
                    ),
                ),
            ),
            snapshot,
        )[0]
        == []
    )


def test_switch_template_uses_device_area_and_excludes_bound_entity():
    room = Room("cucina", "kitchen", None, 0)
    device = DeviceSnapshot("device-one", "kitchen", frozenset())
    entity = EntitySnapshot("switch.one", "switch", None, None, None, "device-one", None)
    snapshot = _snapshot(entity, devices=(device,))
    assert _needs(SuggestionGeneration(rooms=(room,)), snapshot)[0][0]["needs"][0][
        "template_ids"
    ] == ["layer2.channel.ha_switch_v1"]
    bound = ActuatorDefinition("bound", "switch.one", Location("room", room_id="cucina"))
    assert _needs(SuggestionGeneration(rooms=(room,), actuators=(bound,)), snapshot)[0] == []


def test_switch_template_ignores_ineligible_and_other_room_before_valid_entity():
    room = Room("cucina", "kitchen", None, 0)
    other = Room("other", "other", None, 0)
    snapshot = SuggestionHASnapshot(
        (
            AreaSnapshot("kitchen", "Kitchen", None, frozenset()),
            AreaSnapshot("other", "Other", None, frozenset()),
        ),
        (),
        (),
        (DeviceSnapshot("in-kitchen", "kitchen", frozenset()),),
        (
            EntitySnapshot("switch.hidden", "switch", None, None, None, None, "kitchen", False),
            EntitySnapshot("switch.other", "switch", None, None, None, None, "other"),
            EntitySnapshot("switch.valid", "switch", None, None, None, "in-kitchen", None),
        ),
        (),
        (),
    )
    goals, _ = _needs(SuggestionGeneration(rooms=(room, other)), snapshot)
    assert goals[0]["needs"][0]["template_ids"] == ["layer2.channel.ha_switch_v1"]
    precedence = replace(snapshot.entities[-1], area_id="other")
    only_other = replace(snapshot, entities=(precedence,))
    assert _needs(SuggestionGeneration(rooms=(room, other)), only_other)[0] == []
    unlinked = EntitySnapshot("switch.unlinked", "switch", None, None, None, None, None)
    assert _needs(SuggestionGeneration(rooms=(room,)), _snapshot(unlinked))[0] == []


def test_pending_routine_needs_follow_pending_sensor_and_actuator():
    change_set = routine_change_set()
    decoded = decode_change_set(change_set)
    generation = SuggestionGeneration(
        decoded.definitions.rooms,
        decoded.definitions.zones,
        decoded.definitions.persons,
        decoded.definitions.sensors,
        decoded.definitions.actuators,
    )
    _, staged = _needs(generation, _snapshot(), "living", decoded.layer5_edits)
    assert [need["kind"] for need in staged[0]["needs"]] == [
        "channel",
        "generated_producer",
    ]
    assert [need["met"] for need in staged[0]["needs"]] == [True, True]
    assert staged[0]["needs"][1]["fact_ref"] == {
        "fact_type": "occupancy.physical",
        "where": {"scope": "room", "room_id": "living", "zone_id": None, "room_ids": None},
        "previous_cycle": False,
    }
    without_devices = SuggestionGeneration(rooms=generation.rooms)
    _, staged = _needs(without_devices, _snapshot(), "living", decoded.layer5_edits)
    assert [need["met"] for need in staged[0]["needs"]] == [False, False]


def _pending_routine_needs(change_set):
    decoded = decode_change_set(change_set)
    generation = SuggestionGeneration(
        decoded.definitions.rooms,
        decoded.definitions.zones,
        decoded.definitions.persons,
        decoded.definitions.sensors,
        decoded.definitions.actuators,
    )
    return _needs(generation, _snapshot(), "living", decoded.layer5_edits)[1]


@pytest.mark.spec("CA4-230/S1")
def test_pending_routine_with_empty_trigger_keeps_channel_need():
    change_set = routine_change_set()
    reaction = next(edit for edit in change_set["edits"] if edit["object_kind"] == "reaction")
    reaction["payload"]["canonical_descriptor_configuration"]["trigger"] = None
    staged = _pending_routine_needs(change_set)
    assert [need["kind"] for need in staged[0]["needs"]] == ["channel"]
    assert staged[0]["needs"][0]["met"] is True


@pytest.mark.spec("CA4-230/S2")
@pytest.mark.parametrize("bundle", [[], None, [{"action_intent": None}]])
def test_pending_routine_with_incomplete_bundle_keeps_producer_need(bundle):
    change_set = routine_change_set()
    reaction = next(edit for edit in change_set["edits"] if edit["object_kind"] == "reaction")
    reaction["payload"]["canonical_descriptor_configuration"]["bundle"] = bundle
    staged = _pending_routine_needs(change_set)
    assert [need["kind"] for need in staged[0]["needs"]] == ["generated_producer"]
    assert staged[0]["needs"][0]["met"] is True


@pytest.mark.spec("CA4-230/S2")
def test_pending_routine_skips_invalid_members_but_reads_later_valid_member():
    change_set = routine_change_set()
    reaction = next(edit for edit in change_set["edits"] if edit["object_kind"] == "reaction")
    bundle = reaction["payload"]["canonical_descriptor_configuration"]["bundle"]
    reaction["payload"]["canonical_descriptor_configuration"]["bundle"] = [
        None,
        {"action_intent": None},
        *bundle,
    ]
    staged = _pending_routine_needs(change_set)
    assert [need["kind"] for need in staged[0]["needs"]] == ["channel", "generated_producer"]


@pytest.mark.spec("CA4-230/S3")
def test_pending_routine_without_subject_or_configuration():
    change_set = routine_change_set()
    reaction = next(edit for edit in change_set["edits"] if edit["object_kind"] == "reaction")
    reaction["payload"]["subject"] = None
    assert _pending_routine_needs(change_set) == []
    del reaction["payload"]["subject"]
    reaction["payload"]["subject"] = {
        "scope": "room",
        "room_id": "living",
        "zone_id": None,
        "room_ids": None,
    }
    del reaction["payload"]["canonical_descriptor_configuration"]
    staged = _pending_routine_needs(change_set)
    assert len(staged) == 1
    assert staged[0]["needs"] == []


def test_pending_occupancy_need_matches_room_evidence_and_offers_motion():
    decoded = decode_change_set(routine_change_set())
    room = Room("living", "kitchen", None, 0)
    evidence = next(
        sensor
        for sensor in decoded.definitions.sensors
        if sensor.where.scope == "room" and sensor.where.room_id == "living"
    )
    motion = _entity("binary_sensor.motion_other", "binary_sensor", device_class="motion")
    snapshot = _snapshot(motion)
    generation = SuggestionGeneration(rooms=(room,))
    _, staged = _needs(generation, snapshot, "living", decoded.layer5_edits)
    need = staged[0]["needs"][1]
    assert need["met"] is False
    assert need["template_ids"] == ["layer2.occupancy_evidence"]
    assert need["suggestion_keys"] == [
        {"source": "discovery_entity", "source_id": "binary_sensor.motion_other:state"}
    ]
    for changed in (
        replace(evidence, where=Location("room", room_id="other")),
        replace(evidence, fact_type="room_signal.temperature.motion"),
    ):
        _, staged = _needs(
            SuggestionGeneration(rooms=(room,), sensors=(changed,)),
            snapshot,
            "living",
            decoded.layer5_edits,
        )
        assert staged[0]["needs"][1]["met"] is False
    _, staged = _needs(
        SuggestionGeneration(rooms=(room,), sensors=(evidence,)),
        snapshot,
        "living",
        decoded.layer5_edits,
    )
    assert staged[0]["needs"][1]["met"] is True


def test_occupancy_suggestion_keys_only_name_the_queried_room():
    room = Room("living", "kitchen", None, 0)
    other = Room("other", "other", None, 0)
    snapshot = SuggestionHASnapshot(
        (
            AreaSnapshot("kitchen", "Kitchen", None, frozenset()),
            AreaSnapshot("other", "Other", None, frozenset()),
        ),
        (),
        (),
        (),
        (
            EntitySnapshot(
                "binary_sensor.other", "binary_sensor", "motion", None, None, None, "other"
            ),
            EntitySnapshot(
                "binary_sensor.living", "binary_sensor", "motion", None, None, None, "kitchen"
            ),
        ),
        (),
        (),
    )
    edits = decode_change_set(routine_change_set()).layer5_edits
    _, staged = _needs(SuggestionGeneration(rooms=(room, other)), snapshot, "living", edits)
    assert staged[0]["needs"][-1]["suggestion_keys"] == [
        {"source": "discovery_entity", "source_id": "binary_sensor.living:state"}
    ]


def test_pending_reaction_filters_subject_and_keeps_each_matching_add():
    first = deepcopy(decode_change_set(routine_change_set()).layer5_edits[-1])
    second = deepcopy(first)
    second["object_id"] = "second"
    second["payload"]["subject"]["room_id"] = "other"
    generation = SuggestionGeneration(
        rooms=(Room("living", None, "Living", 0), Room("other", None, "Other", 0))
    )
    _, staged = _needs(generation, _snapshot(), "living", (second, first))
    assert [item["reaction_id"] for item in staged] == ["living_lights"]
    second["payload"]["subject"]["room_id"] = "living"
    second["payload"]["canonical_descriptor_configuration"]["trigger"]["fact_type"] = (
        "occupancy.physical"
    )
    _, staged = _needs(generation, _snapshot(), "living", (second, first))
    assert [item["reaction_id"] for item in staged] == ["second", "living_lights"]
    assert staged[0]["needs"][-1]["kind"] == "generated_producer"


def test_goal_descriptors_are_filtered_and_sorted(monkeypatch):
    routine = goal_device_needs.REGISTERED_REACTION_DESCRIPTORS[0]
    earlier = replace(routine, reaction_descriptor_id="a.first")
    unavailable = replace(
        routine,
        reaction_descriptor_id="a.unavailable",
        legal_action_intents=("not_indexed",),
    )
    learner_only = replace(
        routine, reaction_descriptor_id="0.learner", authoring_modes=("learner_proposal",)
    )
    monkeypatch.setattr(
        goal_device_needs,
        "REGISTERED_REACTION_DESCRIPTORS",
        (routine, learner_only, unavailable, earlier),
    )
    generation = SuggestionGeneration(rooms=(Room("cucina", "kitchen", None, 0),))
    goals, _ = _needs(generation, _snapshot(_entity("light.one", "light")))
    assert [goal["reaction_descriptor_id"] for goal in goals] == [
        "a.first",
        "routine.actuation_bundle",
    ]


def test_translation_pairs_are_the_translator_pairs():
    assert core_translation_pairs("light_state") == {
        ("light", "ha_light_v1"),
        ("light", "ha_switch_v1"),
    }
    assert core_translation_pairs("unknown") == frozenset()
    assert translate_light_state("light_state", "light", "ha_switch_v1", False).service == (
        "switch.turn_off"
    )


def test_all_device_suggestion_sources_carry_group_room():
    room = Room("cucina", "kitchen", None, 0)
    registered = ActuatorDefinition(
        "registered", "light.registered", Location("room", room_id="cucina"), device_id="d1"
    )
    snapshot = _snapshot(
        _entity("binary_sensor.motion", "binary_sensor", device_class="motion"),
        EntitySnapshot("sensor.generic", "sensor", None, None, None, "d1", "kitchen"),
        EntitySnapshot("light.unlinked", "light", None, None, None, None, None),
        devices=(DeviceSnapshot("d1", "kitchen", frozenset()),),
    )
    suggestions = compute_configuration_suggestions(
        SuggestionGeneration(rooms=(room,), actuators=(registered,)), snapshot
    )
    groups = {
        item.key.source + ":" + item.key.source_id: item.as_dict()["room_id"]
        for item in suggestions
    }
    assert groups["discovery_entity:binary_sensor.motion:state"] == "cucina"
    assert groups["device_sibling:d1:sensor.generic"] == "cucina"
    assert groups["actuator_entity:light.unlinked:ha_light_v1"] is None
