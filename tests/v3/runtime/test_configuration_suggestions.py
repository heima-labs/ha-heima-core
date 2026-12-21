"""SUG-1 suggestions over one detached HA snapshot."""

from types import SimpleNamespace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.configuration_suggestions import (
    SuggestionGeneration,
    compute_configuration_suggestions,
    is_group_entity,
    template_prefill,
)
from custom_components.heima.v3.runtime.layer2_source_tables import (
    ATTRIBUTE_ROWS,
    ENVIRONMENTAL_SLOTS,
    AttributeRow,
    _attribute_rows,
)
from custom_components.heima.v3.runtime.layer2_suggestion_prefill import attribute_prefill
from custom_components.heima.v3.runtime.object_definition_fingerprint import (
    object_definition_fingerprint,
)
from custom_components.heima.v3.runtime.person_staging import Person
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.suggestion_snapshot import (
    AreaSnapshot,
    DeviceSnapshot,
    EntitySnapshot,
    FloorSnapshot,
    LabelSnapshot,
    PersonSnapshot,
    StateSnapshot,
    SuggestionHASnapshot,
)
from custom_components.heima.v3.runtime.zone_staging import Zone


def _snapshot(*, areas=(), floors=(), labels=(), persons=()):
    return SuggestionHASnapshot(areas, floors, labels, (), (), (), persons)


def _items(generation, snapshot):
    return {
        item.key.source + ":" + item.key.source_id: item
        for item in compute_configuration_suggestions(generation, snapshot)
    }


@pytest.mark.spec("CA4-209/S1")
@pytest.mark.parametrize("domain", ("schedule", "input_boolean", "binary_sensor"))
def test_boolean_state_template_prefills_supported_entity_without_suggestion(domain):
    entity = EntitySnapshot(f"{domain}.casa", domain, None, None, None, None, None)
    snapshot = SuggestionHASnapshot((), (), (), (), (entity,), (), ())
    assert _items(SuggestionGeneration(), snapshot) == {}
    item = template_prefill("layer2.boolean_state", entity, SuggestionGeneration(), snapshot)
    assert item is not None
    assert item.definition["binding"] == {
        "kind": "state_read_binding",
        "entity_id": entity.entity_id,
        "source": "state",
    }
    assert item.definition["interpretation"] == {
        "kind": "mapping_interpretation",
        "mapping": {"on": True, "off": False},
        "default": {"kind": "no_default"},
    }
    assert item.definition["sensor_id"] is None
    assert item.definition["fact_type"] is None
    assert item.definition["where"] is None
    assert set(item.required_decisions) == {"/sensor_id", "/fact_type", "/where"}


def test_boolean_state_template_rejects_numeric_sensor():
    entity = EntitySnapshot("sensor.casa", "sensor", None, None, None, None, None)
    snapshot = SuggestionHASnapshot((), (), (), (), (entity,), (), ())
    assert (
        template_prefill("layer2.boolean_state", entity, SuggestionGeneration(), snapshot) is None
    )


@pytest.mark.spec("CA4-248/S1")
@pytest.mark.spec("CA4-248/S6")
@pytest.mark.parametrize("unit", ["km/h", None, "unknown"])
def test_weather_wind_attribute_prefill_requires_declared_wind_unit(unit):
    entity = EntitySnapshot("weather.home", "weather", None, None, None, None, None)
    attributes = {} if unit is None else {"wind_speed_unit": unit, "wind_speed": 14}
    snapshot = SuggestionHASnapshot(
        (), (), (), (), (entity,), (StateSnapshot("weather.home", "sunny", attributes),), ()
    )
    assert _items(SuggestionGeneration(), snapshot) == {}
    item = template_prefill(
        "layer2.attribute.weather.wind_speed", entity, SuggestionGeneration(), snapshot
    )
    if unit != "km/h":
        assert item is None
        return
    assert item is not None
    assert item.definition["binding"] == {
        "kind": "attribute_read_binding",
        "entity_id": "weather.home",
        "attribute": "wind_speed",
        "source": "attribute",
    }
    assert item.definition["interpretation"] == {"kind": "numeric_interpretation"}
    assert item.definition["unit_contract"] == {
        "source_unit": "km/h",
        "canonical_unit": "km/h",
        "source_unit_authority": "declared_attribute_contract",
        "conversion_ref": None,
    }
    assert item.definition["unit"] == "km/h"
    assert item.definition["expected_device_class"] is None
    assert item.definition["expected_state_class"] is None
    assert item.definition["where"] is None
    assert item.required_decisions == ("/where",)


@pytest.mark.spec("CA4-248/S1")
def test_attribute_row_identities_are_unique_and_closed():
    row = ATTRIBUTE_ROWS[("weather", "wind_speed")]
    with pytest.raises(ValueError, match="Duplicate attribute row"):
        _attribute_rows((row, row))


@pytest.mark.spec("CA4-248/S1")
@pytest.mark.parametrize(
    ("location", "taken", "expected_id", "expected_fact"),
    [
        ("casa", set(), "outdoor_wind", "external.wind.outdoor_wind"),
        ("casa", {"outdoor_wind"}, "outdoor_wind_2", "external.wind.outdoor_wind_2"),
        ("living", set(), "living_wind", "room_signal.wind.living_wind"),
    ],
)
def test_weather_wind_attribute_uses_slot_location_ids(location, taken, expected_id, expected_fact):
    entity = EntitySnapshot("weather.home", "weather", None, None, None, None, None)
    item = attribute_prefill(
        entity,
        ATTRIBUTE_ROWS[("weather", "wind_speed")],
        {"wind_speed_unit": "km/h"},
        location,
        set(taken),
    )
    assert item is not None
    assert item.definition["sensor_id"] == expected_id
    assert item.definition["fact_type"] == expected_fact
    assert item.definition["where"]["scope"] == ("casa" if location == "casa" else "room")
    assert item.required_decisions == ()


@pytest.mark.spec("CA4-248/S1")
def test_attribute_prefill_uses_the_template_row():
    entity = EntitySnapshot("weather.home", "weather", None, None, None, None, None)
    row = AttributeRow(
        "weather",
        "temperature",
        "temperature",
        "temperature_unit",
        ENVIRONMENTAL_SLOTS["temperature"][1],
    )
    item = attribute_prefill(entity, row, {"temperature_unit": "°C"}, None, set())
    assert item is not None
    assert item.definition["binding"]["attribute"] == "temperature"
    assert item.template_id == "layer2.attribute.weather.temperature"


@pytest.mark.spec("CA4-215/S5")
def test_template_prefill_does_not_skip_an_existing_actuator_entity():
    entity = EntitySnapshot("switch.shelly", "switch", None, None, None, None, None)
    snapshot = SuggestionHASnapshot((), (), (), (), (entity,), (), ())
    existing = SimpleNamespace(actuator_id="existing", entity_id="switch.shelly", device_id=None)
    generation = SuggestionGeneration(actuators=(existing,))
    assert _items(generation, snapshot) == {}
    item = template_prefill("layer2.channel.ha_switch_v1", entity, generation, snapshot)
    assert item is not None
    assert item.question == "question.layer2.channel.ha_switch_v1"
    assert item.definition["entity_id"] == "switch.shelly"


@pytest.mark.spec("CA4-218/S3")
@pytest.mark.spec("CA4-218/S4")
def test_hidden_switch_and_visible_light_offer_only_the_light():
    snapshot = SuggestionHASnapshot(
        (),
        (),
        (),
        (),
        (
            EntitySnapshot("switch.hidden", "switch", None, None, None, None, None, False),
            EntitySnapshot("light.visible", "light", None, None, None, None, None),
        ),
        (),
        (),
    )
    items = _items(SuggestionGeneration(), snapshot)
    assert len(items) == 1
    assert next(iter(items.values())).definition["entity_id"] == "light.visible"


@pytest.mark.spec("CA4-218/S4")
@pytest.mark.spec("CA4-220/S7")
def test_visible_relay_has_no_entity_suggestion():
    snapshot = SuggestionHASnapshot(
        (),
        (),
        (),
        (),
        (EntitySnapshot("switch.relay", "switch", None, None, None, "dev", None),),
        (),
        (),
    )
    existing = SimpleNamespace(actuator_id="other", entity_id="light.other", device_id="dev")
    assert _items(SuggestionGeneration(actuators=(existing,)), snapshot) == {}


@pytest.mark.spec("CA4-220/S8")
def test_switch_template_still_asks_its_question():
    entity = EntitySnapshot("switch.sul_tavolo", "switch", None, None, None, None, None)
    snapshot = SuggestionHASnapshot((), (), (), (), (entity,), (), ())
    assert _items(SuggestionGeneration(), snapshot) == {}
    item = template_prefill("layer2.channel.ha_switch_v1", entity, SuggestionGeneration(), snapshot)
    assert item is not None
    assert item.question == "question.layer2.channel.ha_switch_v1"


@pytest.mark.spec("CA4-220/S1")
@pytest.mark.spec("CA4-220/S2")
@pytest.mark.spec("CA4-220/S5")
@pytest.mark.spec("CA4-220/S6")
@pytest.mark.parametrize(
    "attribute,members",
    [
        ("entity_id", ["light.one", "light.two"]),
        ("entity_id", {"light.one", "light.two"}),
        ("group_entities", ["light.one", "light.two"]),
    ],
)
def test_group_is_skipped_and_member_lights_are_independent(attribute, members):
    entities = tuple(
        EntitySnapshot(entity_id, "light", None, None, None, None, None)
        for entity_id in ("light.group", "light.one", "light.two")
    )
    states = (StateSnapshot("light.group", "on", {attribute: members}),)
    snapshot = SuggestionHASnapshot((), (), (), (), entities, states, ())
    items = _items(SuggestionGeneration(), snapshot)
    assert {item.definition["entity_id"] for item in items.values()} == {"light.one", "light.two"}
    group_prefill = template_prefill(
        "layer2.channel.ha_light_v1", entities[0], SuggestionGeneration(), snapshot
    )
    assert group_prefill is not None
    assert group_prefill.definition["entity_id"] == "light.group"
    existing = tuple(
        SimpleNamespace(actuator_id=f"actuator_{index}", entity_id=entity_id, device_id=None)
        for index, entity_id in enumerate(("light.one", "light.two"))
    )
    assert _items(SuggestionGeneration(actuators=existing), snapshot) == {}


@pytest.mark.spec("CA4-220/S10")
def test_light_without_group_attribute_is_suggested():
    entity = EntitySnapshot("light.group", "light", None, None, None, None, None)
    snapshot = SuggestionHASnapshot(
        (), (), (), (), (entity,), (StateSnapshot("light.group", "unavailable", {}),), ()
    )
    items = _items(SuggestionGeneration(), snapshot)
    assert len(items) == 1
    assert next(iter(items.values())).definition["entity_id"] == "light.group"


def test_empty_member_list_is_not_group_membership():
    assert not is_group_entity({"entity_id": []})
    assert not is_group_entity({"group_entities": ()})
    assert is_group_entity({"entity_id": ["light.one"]})


def test_non_entity_id_attribute_is_not_group_membership():
    entity = EntitySnapshot("light.group", "light", None, None, None, None, None)
    snapshot = SuggestionHASnapshot(
        (),
        (),
        (),
        (),
        (entity,),
        (StateSnapshot("light.group", "on", {"entity_id": ["not_an_entity_id"]}),),
        (),
    )
    items = _items(SuggestionGeneration(), snapshot)
    assert len(items) == 1
    assert next(iter(items.values())).definition["entity_id"] == "light.group"


@given(st.sets(st.sampled_from(("light.one", "light.two", "light.three")), min_size=1, max_size=3))
def test_valid_group_membership_never_suggests_the_group(member_ids):
    entities = (
        EntitySnapshot("light.group", "light", None, None, None, None, None),
        *(
            EntitySnapshot(entity_id, "light", None, None, None, None, None)
            for entity_id in member_ids
        ),
    )
    snapshot = SuggestionHASnapshot(
        (),
        (),
        (),
        (),
        entities,
        (StateSnapshot("light.group", "on", {"entity_id": member_ids}),),
        (),
    )
    items = _items(SuggestionGeneration(), snapshot)
    assert {item.definition["entity_id"] for item in items.values()} == member_ids


@pytest.mark.spec("CA4-218/S5")
def test_categorized_temperature_entity_has_no_suggestion():
    entity = EntitySnapshot(
        "sensor.internal", "sensor", "temperature", "measurement", "°C", "device", None, False
    )
    snapshot = SuggestionHASnapshot((), (), (), (), (entity,), (), ())
    registered = SimpleNamespace(
        actuator_id="existing", entity_id="light.other", device_id="device"
    )
    assert _items(SuggestionGeneration(actuators=(registered,)), snapshot) == {}


@pytest.mark.spec("CA4-209/S11")
def test_helper_and_weather_entities_are_not_default_suggestions():
    entities = tuple(
        EntitySnapshot(f"{domain}.example", domain, None, None, None, None, None)
        for domain in ("weather", "climate", "input_boolean", "schedule")
    )
    snapshot = SuggestionHASnapshot((), (), (), (), entities, (), ())
    assert _items(SuggestionGeneration(), snapshot) == {}


@pytest.mark.spec("CA4-218/S6")
def test_explicit_template_prefill_accepts_hidden_switch():
    entity = EntitySnapshot("switch.hidden", "switch", None, None, None, None, None, False)
    snapshot = SuggestionHASnapshot((), (), (), (), (entity,), (), ())
    assert _items(SuggestionGeneration(), snapshot) == {}
    item = template_prefill("layer2.channel.ha_switch_v1", entity, SuggestionGeneration(), snapshot)
    assert item is not None
    assert item.definition["entity_id"] == "switch.hidden"


@pytest.mark.spec("CA4-218/S7")
def test_newly_enabled_entity_appears_on_next_snapshot():
    disabled = EntitySnapshot("light.lamp", "light", None, None, None, None, None, False)
    enabled = EntitySnapshot("light.lamp", "light", None, None, None, None, None)

    def snapshot(entity):
        return SuggestionHASnapshot((), (), (), (), (entity,), (), ())

    assert _items(SuggestionGeneration(), snapshot(disabled)) == {}
    assert "actuator_entity:light.lamp:ha_light_v1" in _items(
        SuggestionGeneration(), snapshot(enabled)
    )


@pytest.mark.spec("CA4-241/S5")
def test_area_room_prefill_and_linked_area_disappears():
    snapshot = _snapshot(
        areas=(AreaSnapshot("living", "Living", "ground", frozenset()),),
        floors=(FloorSnapshot("ground", "Ground", 0),),
    )
    item = _items(SuggestionGeneration(), snapshot)["ha_area:living"]
    assert item.object_kind == "room"
    assert item.definition == {
        "room_id": "living",
        "ha_area_id": "living",
        "display_name": "Living",
        "floor": 0,
        "enclosure": None,
    }
    assert item.required_decisions == ("/enclosure",)
    assert (
        _items(SuggestionGeneration(rooms=(Room("existing", "living", None, 0),)), snapshot) == {}
    )


def test_area_without_floor_needs_floor_and_id_suffix():
    snapshot = _snapshot(areas=(AreaSnapshot("living", "Living", None, frozenset()),))
    item = _items(SuggestionGeneration(rooms=(Room("living", "old", "Other", 2),)), snapshot)[
        "ha_area:living"
    ]
    assert item.definition["room_id"] == "living_2"
    assert item.required_decisions == ("/floor", "/enclosure")


def test_area_suggestions_reserve_prefilled_room_ids():
    generation = SuggestionGeneration(rooms=(Room("cucina", "old", "Existing", 0),))
    snapshot = _snapshot(
        areas=(
            AreaSnapshot("cucina", "Kitchen", None, frozenset()),
            AreaSnapshot("cucina_2", "Second kitchen", None, frozenset()),
        )
    )
    items = _items(generation, snapshot)
    assert items["ha_area:cucina"].definition["room_id"] == "cucina_2"
    assert items["ha_area:cucina_2"].definition["room_id"] == "cucina_2_2"


def test_room_id_skips_multiple_taken_suffixes_and_linked_area_does_not_stop_other_suggestions():
    rooms = (
        Room("living", "old1", "Other", 2),
        Room("living_2", "old2", "Other 2", 2),
        Room("living_3", "old3", "Other 3", 2),
        Room("living_4", "old4", "Other 4", 2),
        Room("linked", "a1", None, 2),
    )
    snapshot = _snapshot(
        areas=(
            AreaSnapshot("a1", "Linked", None, frozenset()),
            AreaSnapshot("living", "Living", None, frozenset()),
        )
    )
    assert (
        _items(SuggestionGeneration(rooms=rooms), snapshot)["ha_area:living"].definition["room_id"]
        == "living_5"
    )


def test_label_zone_uses_linked_rooms_and_disappears_when_satisfied():
    rooms = (Room("living", "a1", None, 0), Room("kitchen", "a2", None, 0))
    snapshot = _snapshot(
        areas=(
            AreaSnapshot("a1", "Living", None, frozenset({"common"})),
            AreaSnapshot("a2", "Kitchen", None, frozenset({"common"})),
        ),
        labels=(
            LabelSnapshot(
                "common",
                "Common",
            ),
        ),
    )
    item = _items(SuggestionGeneration(rooms=rooms), snapshot)["ha_label:common"]
    assert item.object_kind == "zone"
    assert item.required_decisions == ()
    assert item.definition == {
        "zone_id": "common",
        "display_name": "Common",
        "room_ids": ["kitchen", "living"],
    }
    generation = SuggestionGeneration(
        rooms=rooms, zones=(Zone("my_zone", "Common", frozenset({"living", "kitchen"})),)
    )
    assert "ha_label:common" not in _items(generation, snapshot)


def test_label_zone_disappears_with_same_membership_under_another_name():
    rooms = (Room("living", "a1", None, 0), Room("kitchen", "a2", None, 0))
    snapshot = _snapshot(
        areas=(
            AreaSnapshot("a1", "Living", None, frozenset({"common"})),
            AreaSnapshot("a2", "Kitchen", None, frozenset({"common"})),
        ),
        labels=(LabelSnapshot("common", "Common"),),
    )
    generation = SuggestionGeneration(
        rooms=rooms, zones=(Zone("accepted", "My zone", frozenset({"living", "kitchen"})),)
    )
    assert "ha_label:common" not in _items(generation, snapshot)


def test_label_suggestions_reserve_prefilled_zone_ids():
    rooms = (Room("living", "a1", None, 0), Room("other", "other", "Other", 1))
    snapshot = _snapshot(
        areas=(AreaSnapshot("a1", "Living", None, frozenset({"common", "common_2"})),),
        labels=(LabelSnapshot("common", "Common"), LabelSnapshot("common_2", "Other")),
    )
    generation = SuggestionGeneration(
        rooms=rooms, zones=(Zone("common", "Existing", frozenset({"other"})),)
    )
    items = _items(generation, snapshot)
    assert items["ha_label:common"].definition["zone_id"] == "common_2"
    assert items["ha_label:common_2"].definition["zone_id"] == "common_2_2"


def test_empty_or_satisfied_label_does_not_stop_later_label():
    rooms = (Room("a", "a1", None, 0), Room("b", "a2", None, 1))
    snapshot = _snapshot(
        areas=(
            AreaSnapshot("a1", "A", None, frozenset({"used", "new"})),
            AreaSnapshot("a2", "B", None, frozenset({"new"})),
        ),
        labels=(
            LabelSnapshot("empty", "Empty"),
            LabelSnapshot("used", "Used"),
            LabelSnapshot("new", "New"),
        ),
    )
    generation = SuggestionGeneration(rooms=rooms, zones=(Zone("used", "Used", frozenset({"a"})),))
    items = _items(generation, snapshot)
    assert "ha_label:empty" not in items
    assert "ha_label:used" not in items
    assert items["ha_label:new"].object_kind == "zone"
    assert items["ha_label:new"].definition["room_ids"] == ["a", "b"]


def test_floor_zone_needs_two_rooms_and_name_decision_without_ha_floor():
    rooms = (Room("a", "a", "A", 1), Room("b", "b", "B", 1))
    one = _items(SuggestionGeneration(rooms=rooms[:1]), _snapshot())
    assert "floor:1" not in one
    item = _items(SuggestionGeneration(rooms=rooms), _snapshot())["floor:1"]
    assert item.definition == {"zone_id": "floor_1", "display_name": None, "room_ids": ["a", "b"]}
    assert item.required_decisions == ("/display_name",)
    named = _items(
        SuggestionGeneration(rooms=rooms), _snapshot(floors=(FloorSnapshot("upper", "Upper", 1),))
    )["floor:1"]
    assert named.definition["display_name"] == "Upper"
    assert named.required_decisions == ()


@pytest.mark.spec("CA4-255/S2")
def test_floorless_room_joins_no_floor_zone_suggestion():
    rooms = (
        Room("a", "a", "A", None),
        Room("b", "b", "B", None),
        Room("c", "c", "C", 1),
        Room("d", "d", "D", 1),
    )
    items = _items(SuggestionGeneration(rooms=rooms), _snapshot())
    assert "floor:None" not in items
    assert items["floor:1"].definition["room_ids"] == ["c", "d"]


@pytest.mark.spec("CA4-238/S1")
def test_floor_zone_excludes_exterior_room_after_member_threshold():
    rooms = (
        Room("a", "a", "A", 1),
        Room("b", "b", "B", 1),
        Room("outside", "outside", "Outside", 1, "exterior"),
    )
    assert _items(SuggestionGeneration(rooms=rooms), _snapshot())["floor:1"].definition[
        "room_ids"
    ] == ["a", "b"]


@pytest.mark.spec("CA4-238/S2")
def test_floor_zone_exterior_room_does_not_meet_member_threshold():
    rooms = (Room("a", "a", "A", 1), Room("outside", "outside", "Outside", 1, "exterior"))
    assert "floor:1" not in _items(SuggestionGeneration(rooms=rooms), _snapshot())


def test_unnamed_floor_zone_disappears_with_same_membership_under_any_name():
    rooms = (Room("a", "a", "A", 1), Room("b", "b", "B", 1))
    generation = SuggestionGeneration(
        rooms=rooms, zones=(Zone("accepted", "Upstairs", frozenset({"a", "b"})),)
    )
    assert "floor:1" not in _items(generation, _snapshot())


def test_satisfied_and_single_room_floors_do_not_stop_later_floor():
    rooms = (
        Room("one", "one", "One", 0),
        Room("a", "a", "A", 1),
        Room("b", "b", "B", 1),
        Room("c", "c", "C", 2),
        Room("d", "d", "D", 2),
    )
    generation = SuggestionGeneration(
        rooms=rooms, zones=(Zone("floor_1", "First", frozenset({"a", "b"})),)
    )
    snapshot = _snapshot(floors=(FloorSnapshot("f1", "First", 1), FloorSnapshot("f2", "Second", 2)))
    items = _items(generation, snapshot)
    assert "floor:0" not in items
    assert "floor:1" not in items
    assert items["floor:2"].object_kind == "zone"
    assert items["floor:2"].definition["display_name"] == "Second"


@pytest.mark.spec("CA4-210/S1")
@pytest.mark.spec("CA4-210/S2")
def test_person_link_change_is_replace_with_current_fingerprint():
    person = Person("p1", "resident", None)
    snapshot = _snapshot(persons=(PersonSnapshot("p1", "user-1"),))
    item = _items(SuggestionGeneration(persons=(person,)), snapshot)["person_user:p1"]
    assert item.object_kind == "person"
    assert item.operation == "replace"
    assert item.definition == {
        "ha_person_id": "p1",
        "household_role": "resident",
        "ha_user_id": "user-1",
    }
    assert item.expected_fingerprint == object_definition_fingerprint("person", person)
    assert item.required_decisions == ()
    changed = Person("p1", "resident", "old-user")
    assert (
        _items(SuggestionGeneration(persons=(changed,)), snapshot)["person_user:p1"].operation
        == "replace"
    )


@pytest.mark.spec("CA4-210/S3")
@pytest.mark.spec("CA4-210/S4")
def test_person_link_equal_or_absent_has_no_suggestion():
    person = Person("p1", "resident", "user-1")
    generation = SuggestionGeneration(persons=(person,))
    assert _items(generation, _snapshot(persons=(PersonSnapshot("p1", "user-1"),))) == {}
    assert _items(generation, _snapshot(persons=(PersonSnapshot("p1", None),))) == {}
    assert _items(generation, _snapshot()) == {}


def test_person_without_link_or_equal_link_does_not_stop_later_mismatch():
    persons = (
        Person("missing", "resident", None),
        Person("unlinked", "guest", None),
        Person("equal", "resident", "u1"),
        Person("changed", "resident", "old"),
    )
    snapshot = _snapshot(
        persons=(
            PersonSnapshot("unlinked", None),
            PersonSnapshot("equal", "u1"),
            PersonSnapshot("changed", "new"),
        )
    )
    items = _items(SuggestionGeneration(persons=persons), snapshot)
    assert set(items) == {"person_user:changed"}
    assert items["person_user:changed"].definition["ha_user_id"] == "new"


@given(st.permutations(("a", "b", "c")))
def test_area_order_does_not_change_suggestion_order(ids):
    snapshot = _snapshot(
        areas=tuple(AreaSnapshot(area_id, area_id.upper(), None, frozenset()) for area_id in ids)
    )
    keys = tuple(
        item.key.source_id
        for item in compute_configuration_suggestions(SuggestionGeneration(), snapshot)
    )
    assert keys == ("a", "b", "c")


@pytest.mark.spec("CA4-220/S11")
def test_motion_group_yields_no_evidence_candidate():
    entities = tuple(
        EntitySnapshot(entity_id, "binary_sensor", "motion", None, None, None, None)
        for entity_id in ("binary_sensor.pir_group", "binary_sensor.pir_a", "binary_sensor.pir_b")
    )
    states = (
        StateSnapshot(
            "binary_sensor.pir_group",
            "off",
            {"entity_id": ["binary_sensor.pir_a", "binary_sensor.pir_b"]},
        ),
    )
    snapshot = SuggestionHASnapshot((), (), (), (), entities, states, ())
    items = _items(SuggestionGeneration(), snapshot)
    assert {item.key.source_id for item in items.values()} == {
        "binary_sensor.pir_a:state",
        "binary_sensor.pir_b:state",
    }


@pytest.mark.spec("CA4-220/S12")
def test_temperature_group_yields_no_environmental_candidate():
    entities = tuple(
        EntitySnapshot(entity_id, "sensor", "temperature", "measurement", "°C", None, None)
        for entity_id in ("sensor.mean_temp", "sensor.temp_a", "sensor.temp_b")
    )
    states = (
        StateSnapshot(
            "sensor.mean_temp", "21.0", {"entity_id": ["sensor.temp_a", "sensor.temp_b"]}
        ),
    )
    snapshot = SuggestionHASnapshot((), (), (), (), entities, states, ())
    items = _items(SuggestionGeneration(), snapshot)
    assert {item.key.source_id for item in items.values()} == {
        "sensor.temp_a:state",
        "sensor.temp_b:state",
    }


@pytest.mark.parametrize(
    "entity_area,device_area,room,expected_room",
    [
        pytest.param(
            "corridor",
            None,
            Room("corridoio", "corridor", None, 0),
            "corridoio",
            marks=pytest.mark.spec("CA4-221/S1"),
        ),
        pytest.param(
            None,
            "corridor",
            Room("corridoio", "corridor", None, 0),
            "corridoio",
            marks=pytest.mark.spec("CA4-221/S3"),
        ),
        pytest.param(
            "unknown",
            None,
            None,
            None,
            marks=pytest.mark.spec("CA4-221/S4"),
        ),
        pytest.param(
            "outside",
            None,
            Room("esterno", "outside", None, 0, "exterior"),
            "esterno",
            marks=pytest.mark.spec("CA4-221/S5"),
        ),
    ],
)
def test_environmental_candidate_suggests_linked_room(
    entity_area, device_area, room, expected_room
):
    entity = EntitySnapshot(
        "sensor.temperature", "sensor", "temperature", "measurement", "°C", "device", entity_area
    )
    snapshot = SuggestionHASnapshot(
        (),
        (),
        (),
        (DeviceSnapshot("device", device_area, frozenset()),),
        (entity,),
        (),
        (),
    )
    generation = SuggestionGeneration(rooms=() if room is None else (room,))
    item = _items(generation, snapshot)["discovery_entity:sensor.temperature:state"]
    assert item.definition["where"] == (
        None
        if expected_room is None
        else {"scope": "room", "room_id": expected_room, "zone_id": None, "room_ids": None}
    )
    assert item.definition["sensor_id"] == (
        None if expected_room is None else f"{expected_room}_temperature"
    )
    assert item.definition["fact_type"] == (
        None if expected_room is None else f"room_signal.temperature.{expected_room}_temperature"
    )
    assert item.required_decisions == (() if expected_room is not None else ("/where",))


@pytest.mark.spec("CA4-221/S6")
def test_environmental_template_suggests_linked_room():
    entity = EntitySnapshot(
        "sensor.temperature", "sensor", "temperature", "measurement", "°C", None, "corridor"
    )
    generation = SuggestionGeneration(rooms=(Room("corridoio", "corridor", None, 0),))
    item = template_prefill(
        "layer2.environmental.temperature",
        entity,
        generation,
        SuggestionHASnapshot((), (), (), (), (entity,), (), ()),
    )
    assert item is not None
    assert item.definition["where"]["room_id"] == "corridoio"
    assert item.definition["sensor_id"] == "corridoio_temperature"
    assert item.definition["fact_type"] == "room_signal.temperature.corridoio_temperature"
    assert item.required_decisions == ()


@pytest.mark.spec("CA4-221/S9")
def test_occupancy_evidence_keeps_linked_room_prefill():
    entity = EntitySnapshot(
        "binary_sensor.motion", "binary_sensor", "motion", None, None, None, "corridor"
    )
    generation = SuggestionGeneration(rooms=(Room("corridoio", "corridor", None, 0),))
    item = _items(generation, SuggestionHASnapshot((), (), (), (), (entity,), (), ()))[
        "discovery_entity:binary_sensor.motion:state"
    ]
    assert item.definition["where"]["room_id"] == "corridoio"
    assert item.definition["sensor_id"] == "corridoio_motion"
    assert item.definition["physical_evidence_admission"] == "immediate"
    assert "/physical_evidence_admission" not in item.required_decisions
    template = template_prefill(
        "layer2.occupancy_evidence",
        entity,
        generation,
        SuggestionHASnapshot((), (), (), (), (entity,), (), ()),
    )
    assert template is not None
    assert template.definition["physical_evidence_admission"] == "immediate"
    assert "/physical_evidence_admission" not in template.required_decisions
