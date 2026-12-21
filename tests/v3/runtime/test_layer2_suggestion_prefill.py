"""Layer-2 prefill and one-entity suggestion precedence."""

import pytest

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.actuator_staging import ActuatorDefaults, ActuatorDefinition
from custom_components.heima.v3.runtime.configuration_suggestions import (
    SuggestionGeneration,
    compute_configuration_suggestions,
    template_prefill,
)
from custom_components.heima.v3.runtime.layer2_definition_json import (
    decode_layer2_definition,
)
from custom_components.heima.v3.runtime.layer2_suggestion_prefill import (
    actuator_prefill,
    empty_decisions,
    environmental_prefill,
    occupancy_prefill,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.suggestion_snapshot import (
    AreaSnapshot,
    DeviceSnapshot,
    EntitySnapshot,
    SuggestionHASnapshot,
)
from tests.v3.support.occupancy_builders import evidence_sensor
from tests.v3.support.sensor_staging import stage as stage_sensors


@pytest.mark.parametrize(
    ("path", "value", "question", "marked"),
    [
        ("/channels", ["on_off"], "review_required", True),
        ("/channels", ["on_off"], None, False),
        ("/fact_type", "known", "review_required", False),
        ("/where", {"scope": "room", "room_id": None}, None, True),
        ("/where", "known", None, False),
        ("/fact_type", {"scope": "room", "room_id": None}, None, False),
        ("/fact_type", None, None, True),
        ("/fact_type", "", None, True),
        ("/fact_type", [], None, True),
        ("/fact_type", "known", None, False),
    ],
)
def test_empty_decision_conditions(path, value, question, marked):
    assert empty_decisions({path[1:]: value}, (path,), question) == ((path,) if marked else ())


def _entity(
    entity_id,
    device_class=None,
    unit=None,
    *,
    device_id="dev",
    area_id="area",
    state_class="measurement",
):
    return EntitySnapshot(
        entity_id,
        entity_id.split(".")[0],
        device_class,
        state_class,
        unit,
        device_id,
        area_id,
    )


def _snapshot(*entities, devices=()):
    return SuggestionHASnapshot(
        (AreaSnapshot("area", "Living", None, frozenset()),),
        (),
        (),
        devices,
        tuple(entities),
        (),
        (),
    )


def _suggestions(generation, snapshot):
    return [
        item
        for item in compute_configuration_suggestions(generation, snapshot)
        if item.object_kind in ("sensor", "actuator")
    ]


@pytest.mark.spec("CA4-239/S1")
@pytest.mark.spec("CA4-239/S2")
@pytest.mark.parametrize("seconds", (1800, 600))
def test_light_prefills_use_generation_default_without_a_hold_decision(seconds):
    entity = _entity("light.lamp")
    snapshot = _snapshot(entity)
    defaults = None if seconds == 1800 else ActuatorDefaults(Window(seconds))
    generation = SuggestionGeneration(actuator_defaults=defaults)
    suggestion = next(
        item for item in _suggestions(generation, snapshot) if item.object_kind == "actuator"
    )
    template = template_prefill("layer2.channel.ha_light_v1", entity, generation, snapshot)
    for item in (suggestion, template):
        assert item is not None
        assert item.definition["hold_duration"] == {"seconds": seconds}
        assert "/hold_duration" not in item.required_decisions


@pytest.mark.spec("CA4-239/S4")
@pytest.mark.spec("CA4-241/S1")
def test_motion_occupancy_prefills_immediate_admission():
    prefill = occupancy_prefill(_entity("binary_sensor.pir", "motion"), "living", set())
    assert prefill is not None
    assert prefill.template_id == "layer2.occupancy_evidence"
    assert prefill.definition["sensor_id"] == "living_motion"
    assert prefill.definition["fact_type"] == "occupancy.evidence.motion.living_motion"
    assert prefill.definition["correlation_group"] == "device:dev"
    assert prefill.definition["interpretation"]["mapping"] == {"on": True, "off": False}
    assert prefill.definition["physical_evidence_admission"] == "immediate"
    assert prefill.definition["physical_evidence_vacancy"] is None
    assert "/physical_evidence_admission" not in prefill.required_decisions
    assert "/fact_type" not in prefill.required_decisions
    assert "/where" not in prefill.required_decisions


@pytest.mark.spec("CA4-196/S17")
def test_occupancy_prefill_stages_with_immediate_admission():
    prefill = occupancy_prefill(_entity("binary_sensor.pir", "motion"), "living", set())
    assert prefill is not None
    sensor = decode_layer2_definition("sensor", prefill.definition)
    stage_sensors(sensor)


@pytest.mark.spec("CA4-196/S18")
def test_presence_kind_and_suffix_share_device_correlation():
    taken = {"living_presence"}
    prefill = occupancy_prefill(_entity("binary_sensor.presence", "occupancy"), "living", taken)
    assert prefill is not None
    assert prefill.definition["sensor_id"] == "living_presence_2"
    assert prefill.definition["fact_type"] == "occupancy.evidence.presence.living_presence_2"
    assert prefill.definition["correlation_group"] == "device:dev"
    assert occupancy_prefill(_entity("sensor.other", "motion"), "living", set()) is None


@pytest.mark.spec("CA4-196/S19")
def test_occupancy_without_area_requires_room_and_uses_sensor_correlation_when_no_device():
    entity = _entity("binary_sensor.pir", "presence", device_id=None, area_id=None)
    prefill = occupancy_prefill(entity, None, set())
    assert prefill is not None
    assert prefill.definition["where"] is None
    assert prefill.definition["sensor_id"] is None
    assert "/where" in prefill.required_decisions
    selected = occupancy_prefill(entity, "living", set())
    assert selected is not None
    assert selected.definition["correlation_group"] == "sensor:living_presence"


@pytest.mark.spec("CA4-208/S1")
@pytest.mark.spec("CA4-208/S4")
def test_temperature_room_prefill_stages_and_id_is_editable():
    entity = _entity("sensor.temp", "temperature", "°C")
    prefill = environmental_prefill(entity, "living", set())
    assert prefill is not None
    assert prefill.template_id == "layer2.environmental.temperature"
    assert prefill.definition["sensor_id"] == "living_temperature"
    assert prefill.definition["fact_type"] == "room_signal.temperature.living_temperature"
    assert prefill.definition["where"] == {
        "scope": "room",
        "room_id": "living",
        "zone_id": None,
        "room_ids": None,
    }
    assert prefill.definition["unit_contract"]["source_unit"] == "°C"
    assert prefill.definition["interpretation"] == {"kind": "numeric_interpretation"}
    assert prefill.definition["expected_device_class"] == "temperature"
    assert prefill.definition["expected_state_class"] == "measurement"
    assert prefill.required_decisions == ()
    assert decode_layer2_definition("sensor", prefill.definition).sensor_id == "living_temperature"
    changed = dict(
        prefill.definition,
        sensor_id="custom_temp",
        fact_type="room_signal.temperature.custom_temp",
    )
    assert decode_layer2_definition("sensor", changed).sensor_id == "custom_temp"


@pytest.mark.spec("CA4-208/S1")
@pytest.mark.parametrize(
    ("device_class", "unit", "slot"),
    [
        ("temperature", "°C", "temperature"),
        ("humidity", "%", "relative_humidity"),
        ("absolute_humidity", "g/m³", "absolute_humidity"),
        ("pressure", "hPa", "pressure"),
        ("atmospheric_pressure", "inH₂O", "pressure"),
        ("carbon_dioxide", "ppm", "carbon_dioxide"),
        ("illuminance", "lx", "illuminance"),
        ("irradiance", "W/m²", "irradiance"),
        ("pm25", "μg/m³", "pm25"),
        ("wind_speed", "m/s", "wind"),
        ("precipitation", "mm", "precipitation"),
    ],
)
def test_every_auto_slot_has_staged_numeric_template(device_class, unit, slot):
    prefill = environmental_prefill(_entity("sensor.value", device_class, unit), "living", set())
    assert prefill is not None
    assert prefill.template_id == f"layer2.environmental.{slot}"
    assert decode_layer2_definition("sensor", prefill.definition).fact_type == (
        f"room_signal.{slot}.living_{slot}"
    )


def test_environmental_metadata_must_match_a_supported_shape():
    assert environmental_prefill(_entity("sensor.value", "temperature", "lx"), None, set()) is None
    assert (
        environmental_prefill(
            _entity("sensor.value", "temperature", "°C", state_class="total_increasing"),
            None,
            set(),
        )
        is None
    )
    precipitation = environmental_prefill(
        _entity("sensor.rain", "precipitation", "cm", state_class="total_increasing"),
        "casa",
        set(),
    )
    assert precipitation is not None
    assert precipitation.definition["expected_state_class"] == "total_increasing"
    total = environmental_prefill(
        _entity("sensor.rain", "precipitation", "mm", state_class="total"),
        "casa",
        set(),
    )
    assert total is not None
    assert total.definition["expected_state_class"] == "total"


@pytest.mark.spec("CA4-208/S2")
@pytest.mark.spec("CA4-208/S3")
def test_environmental_suffix_and_casa_naming():
    entity = _entity("sensor.lux", "illuminance", "lx")
    room = environmental_prefill(entity, "living", {"living_illuminance"})
    casa = environmental_prefill(entity, "casa", set())
    assert room is not None and casa is not None
    assert room.definition["sensor_id"] == "living_illuminance_2"
    assert room.definition["fact_type"] == "room_signal.illuminance.living_illuminance_2"
    assert casa.definition["sensor_id"] == "outdoor_illuminance"
    assert casa.definition["fact_type"] == "external.illuminance.outdoor_illuminance"
    assert casa.definition["where"] == {
        "scope": "casa",
        "room_id": None,
        "zone_id": None,
        "room_ids": None,
    }
    assert decode_layer2_definition("sensor", casa.definition).where.scope == "casa"


@pytest.mark.spec("CA4-208/S5")
@pytest.mark.spec("CA4-208/S6")
def test_environmental_location_pending_and_contact_not_auto_prefilled():
    pending = environmental_prefill(_entity("sensor.temp", "temperature", "°C"), None, set())
    assert pending is not None
    assert pending.definition["where"] is None
    assert pending.definition["sensor_id"] is None
    assert pending.definition["fact_type"] is None
    assert pending.required_decisions == ("/where",)
    assert environmental_prefill(_entity("binary_sensor.window", "window"), None, set()) is None
    assert (
        environmental_prefill(_entity("binary_sensor.temp", "temperature", "°C"), None, set())
        is None
    )


@pytest.mark.spec("CA4-197/S1")
@pytest.mark.spec("CA4-197/S2")
@pytest.mark.spec("CA4-241/S4")
@pytest.mark.spec("CA4-241/S2")
def test_actuator_catalog_auto_and_review_rows():
    light = actuator_prefill(_entity("light.main"), "living", set())
    switch = actuator_prefill(_entity("switch.shelly"), "living", set())
    assert light is not None and switch is not None
    assert light.template_id == "layer2.channel.ha_light_v1"
    assert light.question is None
    assert light.definition["actuator_id"] == "living_light"
    assert light.definition["channels"][0]["controlled_channel"] == "light"
    assert light.required_decisions == ()
    assert switch.template_id == "layer2.channel.ha_switch_v1"
    assert switch.question == "question.layer2.channel.ha_switch_v1"
    assert "/channels" in switch.required_decisions
    assert switch.grouping_key == "living:ha_switch_v1"
    assert decode_layer2_definition("actuator", light.definition).actuator_id == "living_light"


@pytest.mark.spec("CA4-197/S6")
def test_switch_answer_no_can_be_zero_channel_inventory():
    prefill = actuator_prefill(_entity("switch.washer"), "living", set())
    assert prefill is not None
    zero_channel = dict(prefill.definition, channels=[])
    assert decode_layer2_definition("actuator", zero_channel).channels == ()


@pytest.mark.spec("CA4-197/S7")
@pytest.mark.spec("CA4-197/S9")
@pytest.mark.spec("CA4-241/S3")
def test_actuator_id_suffix_and_missing_room():
    entity = _entity("light.main")
    occupied = actuator_prefill(entity, "living", {"living_light", "living_light_2"})
    missing = actuator_prefill(entity, None, set())
    assert occupied is not None and missing is not None
    assert occupied.definition["actuator_id"] == "living_light_3"
    assert missing.definition["where"] is None
    assert missing.definition["actuator_id"] is None
    assert "/where" in missing.required_decisions
    assert "/actuator_id" in missing.required_decisions
    assert missing.grouping_key is None
    assert actuator_prefill(_entity("cover.window"), "living", set()) is None


@pytest.mark.spec("CA4-197/S10")
@pytest.mark.parametrize(
    ("entity_area", "device_area"),
    [(None, None), ("unmatched_entity", "unmatched_device")],
)
def test_unlinked_room_does_not_supply_missing_entity_location(entity_area, device_area):
    generation = SuggestionGeneration(rooms=(Room("cantina", "cantina", "Cantina", 0),))
    device_id = None if device_area is None else "dev"
    snapshot = _snapshot(
        _entity("binary_sensor.motion", "motion", device_id=device_id, area_id=entity_area),
        _entity("light.lamp", device_id=device_id, area_id=entity_area),
        devices=() if device_id is None else (DeviceSnapshot(device_id, device_area, frozenset()),),
    )
    items = _suggestions(generation, snapshot)
    discovery = next(item for item in items if item.key.source == "discovery_entity")
    actuator = next(item for item in items if item.key.source == "actuator_entity")

    assert discovery.definition["sensor_id"] is None
    assert discovery.definition["fact_type"] is None
    assert discovery.suggested_location is None
    assert actuator.definition["actuator_id"] is None
    assert "/actuator_id" in actuator.required_decisions
    assert actuator.suggested_location is None


@pytest.mark.spec("CA4-211/S1")
@pytest.mark.spec("CA4-211/S2")
@pytest.mark.spec("CA4-211/S3")
@pytest.mark.spec("CA4-241/S6")
def test_one_entity_precedence_and_device_association():
    generation = SuggestionGeneration(
        rooms=(Room("living", "area", "Living", 0),),
        sensors=(evidence_sensor("pir", Location("room", room_id="living")),),
    )
    # The registered Sensor and these three entities share one HA device.
    sensor = generation.sensors[0]
    from dataclasses import replace

    generation = replace(generation, sensors=(replace(sensor, device_id="dev"),))
    snapshot = _snapshot(
        _entity("switch.shelly"),
        _entity("sensor.lux", "illuminance", "lx"),
        _entity("climate.thermostat"),
        devices=(DeviceSnapshot("dev", "area", frozenset()),),
    )
    items = _suggestions(generation, snapshot)
    assert {item.key.source for item in items} == {
        "discovery_entity",
        "device_sibling",
    }
    assert all(item.device_id == "dev" for item in items)
    sibling = next(item for item in items if item.key.source == "device_sibling")
    assert sibling.definition["interpretation"] is None
    assert sibling.required_decisions == ("/sensor_id", "/where", "/fact_type", "/interpretation")


@pytest.mark.spec("CA4-211/S4")
@pytest.mark.spec("CA4-211/S5")
@pytest.mark.spec("CA4-196/S20")
def test_no_sibling_without_registered_device_and_registered_path_suppressed():
    snapshot = _snapshot(
        _entity("climate.thermostat"),
        _entity("binary_sensor.pir", "motion"),
        devices=(DeviceSnapshot("dev", "area", frozenset()),),
    )
    assert {item.key.source for item in _suggestions(SuggestionGeneration(), snapshot)} == {
        "discovery_entity"
    }
    generation = SuggestionGeneration(
        rooms=(Room("living", "area", "Living", 0),),
        sensors=(evidence_sensor("pir", Location("room", room_id="living")),),
    )
    assert _suggestions(generation, snapshot) == []


@pytest.mark.spec("CA4-197/S10")
@pytest.mark.spec("CA4-197/S11")
def test_room_falls_back_to_device_area_and_grouping_is_same_row():
    generation = SuggestionGeneration(rooms=(Room("living", "area", "Living", 0),))
    snapshot = _snapshot(
        _entity("light.one", device_id="dev", area_id=None),
        _entity("light.two", device_id="dev", area_id=None),
        _entity("switch.one", device_id="dev", area_id=None),
        devices=(DeviceSnapshot("dev", "area", frozenset()),),
    )
    items = _suggestions(generation, snapshot)
    light_groups = {
        item.grouping_key for item in items if item.template_id == "layer2.channel.ha_light_v1"
    }
    assert light_groups == {"living:ha_light_v1"}
    assert all(item.template_id != "layer2.channel.ha_switch_v1" for item in items)
    assert {item.definition["actuator_id"] for item in items} == {
        "living_light",
        "living_light_2",
    }


@pytest.mark.spec("CA4-197/S15")
def test_actuator_suggestions_recompute_from_active_generation():
    snapshot = _snapshot(_entity("light.lamp"))
    before = _suggestions(SuggestionGeneration(), snapshot)
    after = _suggestions(SuggestionGeneration(), snapshot)
    assert [item.as_dict() for item in before] == [item.as_dict() for item in after]
    assert len(before) == 1


@pytest.mark.spec("CA4-197/S6")
@pytest.mark.spec("CA4-197/S8")
def test_sensor_read_path_does_not_block_actuator_but_registered_actuator_does():
    sensor = evidence_sensor("pir", Location("room", room_id="living"))
    from dataclasses import replace

    from custom_components.heima.v3.runtime.read_binding_inventory import (
        StagedSensorRead,
        StateReadBinding,
    )
    from custom_components.heima.v3.runtime.sensor_input_staging import (
        stage_sensor_input,
    )

    source = stage_sensor_input(
        StagedSensorRead("pir", StateReadBinding("light.lamp")),
        sensor.sensor_input.interpretation,
    )
    sensor = replace(sensor, sensor_input=source)
    generation = SuggestionGeneration(
        rooms=(Room("living", "area", "Living", 0),), sensors=(sensor,)
    )
    snapshot = _snapshot(_entity("light.lamp"))
    assert [item.key.source for item in _suggestions(generation, snapshot)] == ["actuator_entity"]
    registered = replace(
        generation,
        actuators=(ActuatorDefinition("lamp", "light.lamp", Location("room", room_id="living")),),
    )
    assert _suggestions(registered, snapshot) == []
