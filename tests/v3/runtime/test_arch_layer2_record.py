"""ARCH-1b: the Layer-2 B record is the stored trust boundary."""

import json
from dataclasses import replace
from hashlib import sha256

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.actuator_staging import ActuatorDefaults, ActuatorDefinition
from custom_components.heima.v3.runtime.core_formula_bootstrap import (
    build_initial_core_unit_registry,
)
from custom_components.heima.v3.runtime.declared_context_staging import (
    DeclaredContextCalendarSource,
    GuestStayDefaults,
)
from custom_components.heima.v3.runtime.fusion_staging import DirectStrategy, FactRef, FusionRule
from custom_components.heima.v3.runtime.ha_inventory_snapshot import (
    DerivationAnswer,
    DerivationExclusion,
    DerivationKey,
    HaInventorySnapshot,
    ReconciliationHold,
)
from custom_components.heima.v3.runtime.layer2_definition_json import encode_layer2_definition
from custom_components.heima.v3.runtime.layer2_record import (
    drop_layer2_record_object,
    layer2_definitions,
    layer2_input,
    layer2_objects,
    read_layer2_record,
    stored_state_source_units,
)
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.numeric_interpretation import (
    NumericInterpretation,
    build_core_unit_conversion_registry,
    stage_quantitative_unit_contract,
)
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.person_staging import Person
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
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
from custom_components.heima.v3.runtime.topology_staging import Opening
from custom_components.heima.v3.runtime.zone_staging import Zone, ZoneRoleBinding
from custom_components.heima.v3.storage.read_composed_generation import StoredLayerDefinition
from custom_components.heima.v3.storage.restage_supported_layer2_archive import (
    decode_supported_layer2_definitions,
    restage_supported_layer2_archive,
)
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    stage_layer2_registry_record,
)
from tests.v3.support.layer2_record_views import layer2_record_with_objects
from tests.v3.support.room_builders import room_inputs, stage_test_registry_candidate


def _record():
    return layer2_record_with_objects(
        (
            (
                "room",
                "living",
                encode_layer2_definition("room", Room("living", "living", "Living", 0)),
            ),
        )
    )


def _changed(record, edit, *, rehash=True):
    raw = json.loads(record.definition_bytes)
    edit(raw)
    encoded = canonical_json_bytes(raw)
    ref = record.ref
    if rehash:
        ref = replace(ref, definition_fingerprint=sha256(encoded).hexdigest())
    return StoredLayerDefinition(ref, encoded)


def _tampered_room_record():
    def edit(raw):
        raw["objects"][1]["object_id"] = "wrong"
        raw["objects"].insert(
            1,
            {
                "object_kind": "reconciliation_hold",
                "object_id": "room:living",
                "definition": encode_layer2_definition(
                    "reconciliation_hold",
                    ReconciliationHold("room", "living", None, "staging_error", ()),
                ),
                "assigned": {},
            },
        )

    return _changed(_record(), edit)


@settings(max_examples=20, derandomize=True)
@given(st.text(alphabet="abcxyz", min_size=1, max_size=12))
def test_arch_s1_staging_record_restart_preserves_definitions_and_bytes(name):
    rooms = (Room("living", "living", name, 0),)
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
        GuestStayDefaults(("living",)),
        inventory_snapshot=inventory,
        derivation_answers=answers,
    )
    snapshot = RegistryHASnapshot({}, (), frozenset(), frozenset(), {})
    candidate = stage_test_registry_candidate(
        "candidate-generation", definitions, snapshot, core_channel_bindings=()
    )
    staged = stage_layer2_registry_record(candidate)
    record = read_layer2_record(StoredLayerDefinition(staged.ref, staged.definition_bytes))
    assert record.ref.generation_id == "candidate-generation"
    assert layer2_definitions(record).rooms == candidate.rooms.rooms
    assert (
        restage_supported_layer2_archive(
            record, snapshot, core_channel_bindings=()
        ).definition_bytes
        == staged.definition_bytes
    )


def test_arch_s4_layer2_record_has_no_codec_a_tags():
    assert all(
        marker not in _record().definition_bytes
        for marker in (b"$type", b"$fields", b"$set", b"$map", b"$bytes")
    )


@pytest.mark.parametrize(
    ("edit", "message", "rehash"),
    [
        (lambda raw: raw.update(layer="layer3"), "wrong layer", True),
        (
            lambda raw: raw["objects"][1]["definition"].update(display_name="Changed"),
            "fingerprint",
            False,
        ),
        (lambda raw: raw["objects"][1].update(object_kind="unknown"), "unknown object kind", True),
        (
            lambda raw: raw["objects"][1]["assigned"].update(test=True),
            "assigned must be empty",
            True,
        ),
        (
            lambda raw: raw.update(
                objects=[
                    row for row in raw["objects"] if row["object_kind"] != "guest_stay_defaults"
                ]
            ),
            "defaults count",
            True,
        ),
        (lambda raw: raw["inputs"].pop("person_sources"), "invalid inputs", True),
        (lambda raw: raw["assigned"].update(extra={}), "assigned fields", True),
        (
            lambda raw: raw["assigned"]["resolved_execution"].pop("core_producers"),
            "execution fields",
            True,
        ),
        (
            lambda raw: raw["assigned"]["resolved_execution"]["sensors"].update(sensor="bad"),
            "fingerprint map",
            True,
        ),
    ],
)
def test_arch_layer2_reader_rejects_each_frame_violation(edit, message, rehash):
    with pytest.raises(ValueError, match=message):
        read_layer2_record(_changed(_record(), edit, rehash=rehash))


def test_arch_layer2_reader_decodes_only_requested_objects():
    record = read_layer2_record(_tampered_room_record())
    assert layer2_input(record, "inventory_snapshot") == HaInventorySnapshot()
    assert layer2_objects(record, "reconciliation_hold") == (
        ReconciliationHold("room", "living", None, "staging_error", ()),
    )
    with pytest.raises(ValueError, match="object id differs"):
        layer2_objects(record, "room")


def test_arch_layer2_restart_decode_rejects_tampered_room_id():
    record = read_layer2_record(_tampered_room_record())
    with pytest.raises(ValueError, match="object id differs"):
        decode_supported_layer2_definitions(
            record, RegistryHASnapshot({}, (), frozenset(), frozenset(), {})
        )


@pytest.mark.parametrize(
    ("edit", "valid"),
    [
        (lambda raw: None, True),
        (lambda raw: raw["assigned"].update(resolved_execution=[]), False),
        (lambda raw: raw["assigned"]["resolved_execution"].pop("sensors"), False),
        (lambda raw: raw["assigned"]["resolved_execution"].update(sensors=[]), False),
        (lambda raw: raw["assigned"]["resolved_execution"]["sensors"].update({"": "0" * 64}), True),
        (
            lambda raw: raw["assigned"]["resolved_execution"]["core_producers"].update(
                {"": "0" * 64}
            ),
            False,
        ),
        (lambda raw: raw["assigned"]["resolved_execution"]["sensors"].update(sensor=42), False),
        (
            lambda raw: raw["assigned"]["resolved_execution"]["sensors"].update(sensor="0" * 63),
            False,
        ),
        (
            lambda raw: raw["assigned"]["resolved_execution"]["sensors"].update(sensor="X" * 64),
            False,
        ),
        (
            lambda raw: raw["assigned"]["resolved_execution"]["sensors"].update(sensor="0" * 64),
            True,
        ),
    ],
)
def test_arch_layer2_execution_map_mcdc(edit, valid):
    stored = _changed(_record(), edit)
    if valid:
        assert read_layer2_record(stored).frame.assigned["resolved_execution"]
    else:
        with pytest.raises(ValueError, match="execution"):
            read_layer2_record(stored)


@pytest.mark.parametrize(
    ("kind", "object_id", "value"),
    [
        ("room", "living", Room("living", "living", "Living", 0)),
        ("opening", "window", Opening("window", "living", "window")),
        ("zone", "upper", Zone("upper", "Upper", frozenset({"living"}))),
        ("zone_role_binding", "thermal_envelope", ZoneRoleBinding("thermal_envelope", "upper")),
        ("person", "p1", Person("p1", "resident", None)),
        (
            "declared_context_source",
            "household.guest_stay",
            DeclaredContextCalendarSource("household.guest_stay", ("calendar.home",), ("guest",)),
        ),
        (
            "sensor",
            "motion",
            SensorDefinition(
                stage_sensor_input(
                    StagedSensorRead("motion", StateReadBinding("binary_sensor.motion")),
                    stage_mapping_interpretation({"on": True}),
                ),
                Location("casa"),
                "lab.motion",
            ),
        ),
        (
            "fusion_rule",
            "direct",
            FusionRule(
                "direct",
                (FactRef("lab.motion", Location("casa")),),
                DirectStrategy(),
                "lab.copy",
                Location("casa"),
            ),
        ),
        ("actuator", "lamp", ActuatorDefinition("lamp", "light.lamp", Location("casa"))),
        (
            "derivation_exclusion",
            "ha_area:living",
            DerivationExclusion(DerivationKey("ha_area", "living")),
        ),
        (
            "reconciliation_hold",
            "room:living",
            ReconciliationHold("room", "living", None, "staging_error", ()),
        ),
        (
            "derivation_answer",
            "ha_area:living",
            DerivationAnswer(DerivationKey("ha_area", "living")),
        ),
        ("guest_stay_defaults", "guest_stay_defaults", GuestStayDefaults(())),
        ("actuator_defaults", "actuator_defaults", ActuatorDefaults()),
    ],
)
def test_arch_layer2_reader_all_object_ids(kind, object_id, value):
    objects = (
        ()
        if kind == "guest_stay_defaults"
        else ((kind, object_id, encode_layer2_definition(kind, value)),)
    )
    record = read_layer2_record(layer2_record_with_objects(objects))
    assert layer2_objects(record, kind)[0] == value


@pytest.mark.parametrize(
    "kind", ("room", "zone", "opening", "person", "sensor", "fusion_rule", "actuator")
)
def test_arch_s12_drop_each_bound_kind(kind):
    values = {
        "room": ("living", Room("living", "living", "Living", 0)),
        "zone": ("upper", Zone("upper", "Upper", frozenset({"living"}))),
        "opening": ("window", Opening("window", "living", "window")),
        "person": ("p1", Person("p1", "resident", None)),
        "sensor": (
            "motion",
            SensorDefinition(
                stage_sensor_input(
                    StagedSensorRead("motion", StateReadBinding("binary_sensor.motion")),
                    stage_mapping_interpretation({"on": True}),
                ),
                Location("casa"),
                "lab.motion",
            ),
        ),
        "fusion_rule": (
            "direct",
            FusionRule(
                "direct",
                (FactRef("lab.motion", Location("casa")),),
                DirectStrategy(),
                "lab.copy",
                Location("casa"),
            ),
        ),
        "actuator": ("lamp", ActuatorDefinition("lamp", "light.lamp", Location("casa"))),
    }
    object_id, value = values[kind]
    record = read_layer2_record(
        layer2_record_with_objects(((kind, object_id, encode_layer2_definition(kind, value)),))
    )
    dropped = drop_layer2_record_object(record, kind, object_id)
    assert not layer2_objects(dropped, kind)
    assert b"$fields" not in dropped.definition_bytes
    stored = json.loads(dropped.definition_bytes)
    assert not any(
        (item["object_kind"], item["object_id"]) == (kind, object_id) for item in stored["objects"]
    )
    assert stored["layer"] == "layer2"
    assert set(stored["inputs"]) == {"inventory_snapshot", "person_sources", "generated_stability"}
    assert set(stored["assigned"]) == {"resolved_execution"}
    with pytest.raises(ValueError, match="no unique declaration"):
        drop_layer2_record_object(dropped, kind, object_id)


def test_arch_s12_person_drop_removes_matching_source_only():
    record = read_layer2_record(
        _changed(
            layer2_record_with_objects(
                (
                    (
                        "person",
                        "p1",
                        encode_layer2_definition("person", Person("p1", "resident", None)),
                    ),
                )
            ),
            lambda raw: raw["inputs"].update(
                person_sources=[
                    {"ha_person_id": "p1", "entity_id": "person.p1", "device_tracker_count": 1},
                    {"ha_person_id": "p2", "entity_id": "person.p2", "device_tracker_count": 0},
                ]
            ),
        )
    )
    dropped = drop_layer2_record_object(record, "person", "p1")
    assert layer2_input(dropped, "person_sources") == (HAPersonSource("p2", "person.p2", 0),)
    assert json.loads(dropped.definition_bytes)["inputs"]["person_sources"] == [
        {"ha_person_id": "p2", "entity_id": "person.p2", "device_tracker_count": 0}
    ]


@pytest.mark.parametrize(
    "mode", ("no_contract", "ha_state_metadata", "declared_attribute_contract")
)
def test_arch_s8_stored_state_units_select_only_ha_metadata(mode):
    contract = None
    binding = StateReadBinding("sensor.angle")
    if mode != "no_contract":
        contract = stage_quantitative_unit_contract(
            source_unit="deg",
            canonical_unit="deg",
            source_unit_authority=mode,
            conversion_ref=None,
            registry=build_initial_core_unit_registry(),
        )
        if mode == "declared_attribute_contract":
            binding = AttributeReadBinding("sensor.angle", "bearing")
    source = stage_sensor_input(
        StagedSensorRead("angle", binding),
        NumericInterpretation()
        if contract is not None
        else stage_mapping_interpretation({"on": True}),
        unit_contract=contract,
        expected_unit="deg" if contract is not None else None,
        staged_source_unit="deg" if mode == "ha_state_metadata" else None,
    )
    sensor = SensorDefinition(source, Location("casa"), "lab.angle")
    record = read_layer2_record(
        layer2_record_with_objects(
            (("sensor", "angle", encode_layer2_definition("sensor", sensor)),)
        )
    )
    assert stored_state_source_units(record) == (
        {"sensor.angle": "deg"} if mode == "ha_state_metadata" else {}
    )


def test_arch_layer2_objects_uses_supplied_unit_registry():
    registry = build_core_unit_conversion_registry(frozenset({"custom_unit"}), ())
    contract = stage_quantitative_unit_contract(
        source_unit="custom_unit",
        canonical_unit="custom_unit",
        source_unit_authority="declared_attribute_contract",
        conversion_ref=None,
        registry=registry,
    )
    sensor = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("measure", AttributeReadBinding("sensor.measure", "value")),
            NumericInterpretation(),
            unit_contract=contract,
            expected_unit="custom_unit",
        ),
        Location("casa"),
        "lab.measure",
    )
    record = read_layer2_record(
        layer2_record_with_objects(
            (("sensor", "measure", encode_layer2_definition("sensor", sensor)),)
        )
    )
    assert layer2_objects(record, "sensor", unit_registry=registry) == (sensor,)
