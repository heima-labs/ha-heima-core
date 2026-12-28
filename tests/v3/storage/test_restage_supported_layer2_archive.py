"""Supported Layer-2 archives must restage exactly before any activation."""

import json
from dataclasses import replace
from hashlib import sha256
from types import SimpleNamespace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.actuator_staging import (
    INITIAL_CORE_CHANNEL_BINDINGS,
    ActuatorChannel,
    ActuatorDefaults,
    ActuatorDefinition,
    CoreChannelBinding,
)
from custom_components.heima.v3.runtime.calendar_interpretation import (
    stage_calendar_interpretation,
    stage_keyword_classifier,
)
from custom_components.heima.v3.runtime.core_formula_bootstrap import (
    build_core_formula_registry,
    build_initial_core_unit_registry,
)
from custom_components.heima.v3.runtime.declared_context_staging import GuestStayDefaults
from custom_components.heima.v3.runtime.fusion_staging import DirectStrategy, FactRef, FusionRule
from custom_components.heima.v3.runtime.layer2_record import (
    layer2_objects,
    read_layer2_record,
)
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.numeric_interpretation import (
    NumericInterpretation,
    build_core_unit_conversion_registry,
    stage_quantitative_unit_contract,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    CalendarWindowReadBinding,
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.successor_change_set import decode_successor_change_set
from custom_components.heima.v3.storage.read_composed_generation import StoredLayerDefinition
from custom_components.heima.v3.storage.restage_supported_layer2_archive import (
    restage_supported_layer2_archive,
)
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    stage_layer2_registry_record,
)
from tests.v3.support.first_start_builders import sample_states
from tests.v3.support.occupancy_builders import numeric_sensor_edit
from tests.v3.support.room_builders import stage_test_registry_candidate
from tests.v3.support.successor_builders import stage_decoded_change_set, successor_base


def _changed_record(archive, edit):
    raw = json.loads(archive.definition_bytes)
    edit(raw)
    encoded = canonical_json_bytes(raw)
    ref = replace(archive.ref, definition_fingerprint=sha256(encoded).hexdigest())
    return read_layer2_record(StoredLayerDefinition(ref, encoded))


CORE = CoreChannelBinding("light", "light_state_v1", "ha_light_v1", frozenset({"light"}), True)
SNAPSHOT = RegistryHASnapshot({}, (), frozenset(), frozenset(), {"light.lamp": "Lamp"})
HOUSE = Location("casa")


def _archive(policy="reconcile", defaults=None):
    from tests.v3.support.room_builders import room_inputs

    rooms = (Room("living", "living", "Living", 0),)
    inventory, answers = room_inputs(rooms)
    sensor = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("power", StateReadBinding("binary_sensor.power")),
            stage_mapping_interpretation({"on": True}, default=False),
        ),
        HOUSE,
        "lab.power",
        recovery_observation="power_evidence",
    )
    fusion = FusionRule(
        "power_copy", (FactRef("lab.power", HOUSE),), DirectStrategy(), "lab.power_copy", HOUSE
    )
    actuator = ActuatorDefinition(
        "lamp",
        "light.lamp",
        Location("room", room_id="living"),
        channels=(ActuatorChannel("on_off", "light", "light_state_v1", "ha_light_v1"),),
        power_recovery_policy=policy,
    )
    original = stage_test_registry_candidate(
        "layer2-g1",
        RegistryDefinitions(
            rooms,
            (),
            (),
            (),
            (),
            (sensor,),
            (fusion,),
            (actuator,),
            (),
            GuestStayDefaults(("living",)),
            actuator_defaults=defaults,
            inventory_snapshot=inventory,
            derivation_answers=answers,
        ),
        SNAPSHOT,
        core_channel_bindings=(CORE,),
    )
    record = stage_layer2_registry_record(original)
    archive = read_layer2_record(StoredLayerDefinition(record.ref, record.definition_bytes))
    return archive, original


@pytest.mark.spec("CA4-239/S1")
@pytest.mark.spec("CA4-239/S2")
def test_optional_actuator_defaults_restage_without_field_and_round_trip_authored_value():
    old_archive, old = _archive()
    assert (
        restage_supported_layer2_archive(
            old_archive, SNAPSHOT, core_channel_bindings=(CORE,)
        ).actuator_defaults
        is None
    )
    authored_archive, authored = _archive(defaults=ActuatorDefaults(Window(600)))
    resumed = restage_supported_layer2_archive(
        authored_archive, SNAPSHOT, core_channel_bindings=(CORE,)
    )
    assert resumed.actuator_defaults == ActuatorDefaults(Window(600))
    assert resumed.definition_bytes == authored.definition_bytes
    assert old.actuator_defaults is None


@pytest.mark.parametrize("policy", ["never", "reconcile", "require_confirmation"])
def test_supported_archive_restages_exact_candidate_and_recovery_set(policy):
    archive, original = _archive(policy)
    resumed = restage_supported_layer2_archive(archive, SNAPSHOT, core_channel_bindings=(CORE,))
    assert resumed.definition_bytes == original.definition_bytes
    assert resumed.definition_fingerprint == archive.ref.definition_fingerprint
    assert resumed.fusions.evaluation_order == ("power_copy",)
    expected = ["power"] if policy == "never" else ["lamp/on_off", "power"]
    assert (
        sorted(member.member_key for member in resumed.recovery.observation_set.members) == expected
    )


@given(st.permutations(("alpha", "beta", "gamma")))
@settings(max_examples=6)
def test_arch_s10_room_input_permutations_store_and_restage_in_id_order(ids):
    from custom_components.heima.v3.runtime.registry_candidate import stage_registry_candidate
    from tests.v3.support.room_builders import room_inputs

    rooms = tuple(Room(room_id, room_id, room_id.title(), 0) for room_id in ids)
    inventory, answers = room_inputs(rooms)
    definitions = RegistryDefinitions(
        rooms,
        (),
        (),
        (),
        (),
        (),
        (),
        (),
        (),
        GuestStayDefaults(()),
        inventory_snapshot=inventory,
        derivation_answers=answers,
    )
    candidate = stage_registry_candidate(
        "arch-s10",
        definitions,
        RegistryHASnapshot({}, (), frozenset(), frozenset(), {}),
        core_channel_bindings=(),
    )
    assert tuple(room.room_id for room in candidate.rooms.rooms) == ("alpha", "beta", "gamma")
    record = stage_layer2_registry_record(candidate)
    archive = read_layer2_record(StoredLayerDefinition(record.ref, record.definition_bytes))
    resumed = restage_supported_layer2_archive(
        archive,
        RegistryHASnapshot({}, (), frozenset(), frozenset(), {}),
        core_channel_bindings=(),
    )
    assert resumed.definition_bytes == candidate.definition_bytes
    assert resumed.definition_fingerprint == candidate.definition_fingerprint


def test_arch_s10_successor_add_sorts_first_and_restages():
    base, _ = successor_base()
    decoded = decode_successor_change_set(
        {
            "base_composed_generation_id": base.producers.manifest.composed_generation_id,
            "edits": [numeric_sensor_edit("aaa_lux", {"scope": "room", "room_id": "living"})],
        },
        base,
    )
    sensor_ids = tuple(sensor.sensor_id for sensor in decoded.definitions.sensors)
    assert sensor_ids == ("illuminance", "motion", "aaa_lux")
    assert sensor_ids != tuple(sorted(sensor_ids))

    base_states = sample_states()
    added_state = SimpleNamespace(state="10", attributes={"unit_of_measurement": "lx"})
    states = SimpleNamespace(
        get=lambda entity_id: (
            added_state if entity_id == "sensor.aaa_lux" else base_states.get(entity_id)
        )
    )
    candidate = stage_decoded_change_set(decoded, states=states)
    assert tuple(sensor.sensor_id for sensor in candidate.sensors.sensors) == (
        "aaa_lux",
        "illuminance",
        "motion",
    )
    sorted_decoded = replace(
        decoded,
        definitions=replace(
            decoded.definitions,
            sensors=tuple(sorted(decoded.definitions.sensors, key=lambda sensor: sensor.sensor_id)),
        ),
    )
    assert (
        candidate.definition_bytes
        == stage_decoded_change_set(sorted_decoded, states=states).definition_bytes
    )

    record = stage_layer2_registry_record(candidate)
    archive = read_layer2_record(StoredLayerDefinition(record.ref, record.definition_bytes))
    resumed = restage_supported_layer2_archive(
        archive,
        RegistryHASnapshot(
            {},
            (),
            frozenset(),
            frozenset(),
            {},
            sensor_state_units={"sensor.illuminance": "lx", "sensor.aaa_lux": "lx"},
        ),
        core_channel_bindings=INITIAL_CORE_CHANNEL_BINDINGS,
        unit_registry=build_initial_core_unit_registry(),
        formulas=build_core_formula_registry(),
    )
    assert resumed.definition_bytes == candidate.definition_bytes
    assert resumed.definition_fingerprint == candidate.definition_fingerprint


@given(st.data())
@settings(max_examples=6)
def test_arch_s10_successor_sensor_permutations_store_identical_bytes(data):
    base, _ = successor_base()
    decoded = decode_successor_change_set(
        {
            "base_composed_generation_id": base.producers.manifest.composed_generation_id,
            "edits": [numeric_sensor_edit("aaa_lux", {"scope": "room", "room_id": "living"})],
        },
        base,
    )
    assert len(decoded.definitions.sensors) == 3
    sensors = data.draw(st.permutations(decoded.definitions.sensors))
    base_states = sample_states()
    added_state = SimpleNamespace(state="10", attributes={"unit_of_measurement": "lx"})
    states = SimpleNamespace(
        get=lambda entity_id: (
            added_state if entity_id == "sensor.aaa_lux" else base_states.get(entity_id)
        )
    )
    permuted = replace(decoded, definitions=replace(decoded.definitions, sensors=sensors))
    sorted_decoded = replace(
        decoded,
        definitions=replace(
            decoded.definitions,
            sensors=tuple(sorted(decoded.definitions.sensors, key=lambda sensor: sensor.sensor_id)),
        ),
    )
    assert stage_decoded_change_set(permuted, states=states).definition_bytes == (
        stage_decoded_change_set(sorted_decoded, states=states).definition_bytes
    )


def test_changed_live_ha_or_core_binding_blocks_restart():
    archive, _ = _archive()
    absent = replace(SNAPSHOT, actuator_entity_names={})
    with pytest.raises(ValueError, match="absent from staging snapshot"):
        restage_supported_layer2_archive(archive, absent, core_channel_bindings=(CORE,))
    with pytest.raises(ValueError, match="core channel|binding"):
        restage_supported_layer2_archive(archive, SNAPSHOT, core_channel_bindings=())


def test_stored_resolved_execution_drift_blocks_restart():
    archive, _ = _archive()
    altered = _changed_record(
        archive,
        lambda raw: raw["assigned"]["resolved_execution"]["sensors"].update(power="0" * 64),
    )
    with pytest.raises(ValueError, match="differs from stored archive"):
        restage_supported_layer2_archive(altered, SNAPSHOT, core_channel_bindings=(CORE,))


@pytest.mark.parametrize("drift", ("none", "bytes", "fingerprint"))
def test_arch_layer2_restage_compare_mcdc(drift):
    archive, original = _archive()
    if drift == "bytes":
        archive = replace(archive, definition_bytes=b"{}")
    if drift == "fingerprint":
        archive = replace(archive, ref=replace(archive.ref, definition_fingerprint="0" * 64))
    if drift == "none":
        assert (
            restage_supported_layer2_archive(
                archive, SNAPSHOT, core_channel_bindings=(CORE,)
            ).definition_bytes
            == original.definition_bytes
        )
    else:
        with pytest.raises(ValueError, match="differs from stored archive"):
            restage_supported_layer2_archive(archive, SNAPSHOT, core_channel_bindings=(CORE,))


@given(st.permutations((0, 1)))
@settings(max_examples=2)
def test_arch_s8_mixed_sensor_inventory_restages_in_original_order(order):
    archive, original = _archive()
    existing = original.sensors.sensors[0]
    registry = build_core_unit_conversion_registry(frozenset({"°C"}), ())
    unit = stage_quantitative_unit_contract(
        source_unit="°C",
        canonical_unit="°C",
        source_unit_authority="ha_state_metadata",
        conversion_ref=None,
        registry=registry,
    )
    numeric = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("temperature", StateReadBinding("sensor.temperature")),
            NumericInterpretation(),
            unit_contract=unit,
            expected_unit="°C",
            staged_source_unit="°C",
        ),
        HOUSE,
        "lab.temperature",
        numeric_bounds=(-20, 60),
        recovery_observation="observed",
    )
    ordered_sensors = (numeric, existing) if order == (0, 1) else (existing, numeric)
    from tests.v3.support.room_builders import room_inputs

    rooms = (Room("living", "living", "Living", 0),)
    inventory, answers = room_inputs(rooms)
    definitions = RegistryDefinitions(
        rooms,
        (),
        (),
        (),
        (),
        ordered_sensors,
        (),
        (),
        (),
        GuestStayDefaults(("living",)),
        inventory_snapshot=inventory,
        derivation_answers=answers,
    )
    unit_snapshot = replace(SNAPSHOT, sensor_state_units={"sensor.temperature": "°C"})
    candidate = stage_test_registry_candidate(
        "layer2-g2", definitions, unit_snapshot, core_channel_bindings=(CORE,)
    )
    record = stage_layer2_registry_record(candidate)
    mixed = read_layer2_record(StoredLayerDefinition(record.ref, record.definition_bytes))
    resumed = restage_supported_layer2_archive(
        mixed,
        unit_snapshot,
        core_channel_bindings=(CORE,),
        unit_registry=registry,
    )
    assert tuple(sensor.sensor_id for sensor in resumed.sensors.sensors) == tuple(
        sensor.sensor_id for sensor in ordered_sensors
    )
    assert resumed.definition_fingerprint == candidate.definition_fingerprint
    assert resumed.sensors.value_contracts == candidate.sensors.value_contracts
    with pytest.raises(StagingFailure, match="HA state unit must match"):
        restage_supported_layer2_archive(mixed, SNAPSHOT, core_channel_bindings=(CORE,))
    with pytest.raises(ValueError, match="staged source contract"):
        restage_supported_layer2_archive(
            mixed, SNAPSHOT, core_channel_bindings=(CORE,), unit_registry=registry
        )
    assert (
        restage_supported_layer2_archive(
            mixed, unit_snapshot, core_channel_bindings=(CORE,)
        ).definition_fingerprint
        == candidate.definition_fingerprint
    )
    with pytest.raises(StagingFailure, match="staged source contract") as changed:
        restage_supported_layer2_archive(
            mixed,
            replace(unit_snapshot, sensor_state_units={"sensor.temperature": "°F"}),
            core_channel_bindings=(CORE,),
            unit_registry=registry,
        )
    assert (changed.value.owner_layer, changed.value.object_kind, changed.value.object_id) == (
        None,
        None,
        None,
    )


def test_calendar_sensor_restages_with_keyword_priority_and_vocabulary():
    from tests.v3.support.room_builders import room_inputs

    rooms = (Room("living", "living", "Living", 0),)
    inventory, answers = room_inputs(rooms)
    classifier = stage_keyword_classifier(
        {"holiday": ["vacation"], "work": ["meeting"]}, ["holiday", "work"]
    )
    calendar = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("agenda", CalendarWindowReadBinding("calendar.home")),
            stage_calendar_interpretation(classifier),
        ),
        HOUSE,
        "lab.agenda",
        recovery_observation="observed",
    )
    definitions = RegistryDefinitions(
        rooms,
        (),
        (),
        (),
        (),
        (calendar,),
        (),
        (),
        (),
        GuestStayDefaults(("living",)),
        inventory_snapshot=inventory,
        derivation_answers=answers,
    )
    snapshot = replace(SNAPSHOT, calendar_ids=frozenset({"calendar.home"}))
    candidate = stage_test_registry_candidate(
        "layer2-calendar", definitions, snapshot, core_channel_bindings=(CORE,)
    )
    record = stage_layer2_registry_record(candidate)
    archive = read_layer2_record(StoredLayerDefinition(record.ref, record.definition_bytes))
    resumed = restage_supported_layer2_archive(archive, snapshot, core_channel_bindings=(CORE,))
    assert resumed.definition_fingerprint == candidate.definition_fingerprint
    assert resumed.sensors.value_contracts == candidate.sensors.value_contracts
    assert (
        resumed.sensors.sensors[0].sensor_input.interpretation.classifier.classify(
            ("meeting", "vacation")
        )
        == "holiday"
    )

    def sensor(raw):
        return next(
            item["definition"] for item in raw["objects"] if item["object_kind"] == "sensor"
        )

    for edit, expected_path in (
        (
            lambda raw: sensor(raw)["interpretation"].update(priority_order=["holiday"]),
            "/interpretation",
        ),
        (
            lambda raw: sensor(raw)["interpretation"].update(keywords={}, priority_order=[]),
            "/interpretation",
        ),
        (
            lambda raw: sensor(raw).update(unit_contract={"unknown": True}),
            "/unit_contract/canonical_unit",
        ),
        (lambda raw: sensor(raw).update(unit="°C"), None),
    ):
        with pytest.raises(StagingFailure) as caught:
            layer2_objects(_changed_record(archive, edit), "sensor")
        assert caught.value.code in {"invalid_value", "required"}
        assert caught.value.field_path == expected_path


@given(st.sampled_from(["never", "reconcile", "require_confirmation"]))
@settings(max_examples=3)
def test_property_recovery_policy_and_archive_fingerprint_survive_restage(policy):
    archive, original = _archive(policy)
    resumed = restage_supported_layer2_archive(archive, SNAPSHOT, core_channel_bindings=(CORE,))
    assert (
        resumed.actuators.by_id["lamp"].power_recovery_policy
        == original.actuators.by_id["lamp"].power_recovery_policy
    )
    assert resumed.definition_fingerprint == original.definition_fingerprint
