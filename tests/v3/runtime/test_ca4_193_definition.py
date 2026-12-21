"""CA4-193: editable Layer-2 definitions have one complete JSON image."""

from copy import deepcopy

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.actuator_staging import (
    ActuatorChannel,
    ActuatorDefinition,
)
from custom_components.heima.v3.runtime.change_set_staging import decode_change_set
from custom_components.heima.v3.runtime.core_formula_bootstrap import (
    build_initial_core_unit_registry,
)
from custom_components.heima.v3.runtime.fusion_staging import (
    FactRef,
    FormulaStrategy,
    FusionRule,
    Stability,
)
from custom_components.heima.v3.runtime.layer2_definition_json import (
    decode_layer2_definition,
    encode_layer2_definition,
)
from custom_components.heima.v3.runtime.mapping_interpretation import (
    NO_DEFAULT,
    stage_mapping_interpretation,
)
from custom_components.heima.v3.runtime.numeric_interpretation import (
    Bucket,
    NumericInterpretation,
    stage_bucket_interpretation,
    stage_quantitative_unit_contract,
)
from custom_components.heima.v3.runtime.object_definition_fingerprint import (
    object_definition_fingerprint,
)
from custom_components.heima.v3.runtime.person_staging import Person
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.topology_staging import Opening

ROOM = Location("room", room_id="living")


def sensor(interpretation, *, attribute=False):
    binding = (
        AttributeReadBinding("sensor.lx", "value") if attribute else StateReadBinding("sensor.lx")
    )
    quantitative = type(interpretation) in (
        NumericInterpretation,
        type(stage_bucket_interpretation((Bucket("low", 1), Bucket("high", None)))),
    )
    contract = None
    if quantitative:
        contract = stage_quantitative_unit_contract(
            source_unit="lx",
            canonical_unit="lx",
            source_unit_authority="declared_attribute_contract"
            if attribute
            else "ha_state_metadata",
            conversion_ref=None,
            registry=build_initial_core_unit_registry(),
        )
    read = stage_sensor_input(
        StagedSensorRead("light_level", binding),
        interpretation,
        unit_contract=contract,
        expected_unit="lx" if quantitative else None,
        staged_source_unit="lx" if quantitative else None,
    )
    return SensorDefinition(read, ROOM, "room_signal.illuminance")


def check_round_trip(kind, value):
    definition = encode_layer2_definition(kind, value)
    restored = decode_layer2_definition(kind, definition)
    assert restored == value
    assert encode_layer2_definition(kind, restored) == definition
    assert canonical_json_bytes(encode_layer2_definition(kind, restored)) == canonical_json_bytes(
        definition
    )
    return definition


@pytest.mark.spec("CA4-193/S1")
def test_object_definition_can_be_resubmitted_unchanged():
    room = Room("living", "living", "Living", 0)
    definition = check_round_trip("room", room)
    assert object_definition_fingerprint(
        "room", decode_layer2_definition("room", definition)
    ) == object_definition_fingerprint("room", room)


@pytest.mark.spec("CA4-193/S2")
def test_numeric_sensor_definition():
    definition = check_round_trip("sensor", sensor(NumericInterpretation()))
    assert definition["binding"]["kind"] == "state_read_binding"
    assert definition["interpretation"] == {"kind": "numeric_interpretation"}
    assert definition["unit_contract"]["source_unit"] == "lx"
    assert definition["display_name"] is None


@pytest.mark.spec("CA4-193/S3")
def test_mapping_sensor_definition_and_no_default():
    definition = check_round_trip(
        "sensor",
        sensor(stage_mapping_interpretation({"on": True, "off": False}, default=NO_DEFAULT)),
    )
    assert definition["interpretation"]["default"] == {"kind": "no_default"}
    assert definition["interpretation"]["kind"] == "mapping_interpretation"


@pytest.mark.spec("CA4-193/S4")
def test_hysteresis_definition_has_both_inputs_and_null_stability():
    rule = FusionRule(
        "dark",
        (
            FactRef("room_signal.illuminance", ROOM),
            FactRef("room_signal.dark", ROOM, previous_cycle=True),
        ),
        FormulaStrategy(
            "numeric.hysteresis_condition.v1",
            {
                "source_unit": "lx",
                "direction": "below",
                "entry_threshold": 20,
                "exit_threshold": 40,
            },
        ),
        "room_signal.dark",
        ROOM,
    )
    definition = check_round_trip("fusion_rule", rule)
    assert definition["inputs"][1]["previous_cycle"] is True
    assert definition["strategy"]["kind"] == "formula_strategy"
    assert definition["stability"] is None


@pytest.mark.spec("CA4-193/S5")
@pytest.mark.spec("CA4-193/S6")
@pytest.mark.spec("CA4-193/S7")
@pytest.mark.parametrize(
    ("change", "code", "path"),
    [
        (lambda d: d.pop("display_name"), "required", "/display_name"),
        (lambda d: d.update(extra=1), "invalid_value", "/extra"),
        (lambda d: d["binding"].pop("kind"), "required", "/binding/kind"),
        (
            lambda d: d["binding"].update(kind="unknown"),
            "invalid_value",
            "/binding/kind",
        ),
        (lambda d: d["binding"].update(kind=[]), "invalid_type", "/binding/kind"),
    ],
)
def test_invalid_fields_have_exact_error(change, code, path):
    definition = deepcopy(encode_layer2_definition("sensor", sensor(NumericInterpretation())))
    change(definition)
    with pytest.raises(StagingFailure) as caught:
        decode_layer2_definition("sensor", definition)
    assert (caught.value.code, caught.value.field_path, caught.value.params) == (
        code,
        path,
        {},
    )


@pytest.mark.spec("CA4-193/S7")
def test_invalid_union_member_binds_edit_identity():
    definition = encode_layer2_definition("sensor", sensor(NumericInterpretation()))
    definition["interpretation"]["kind"] = "unknown"
    edit = {
        "owner_layer": "layer2",
        "object_kind": "sensor",
        "object_id": "light_level",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": definition,
    }
    with pytest.raises(StagingFailure) as caught:
        decode_change_set({"base_composed_generation_id": None, "edits": [edit]})
    failure = caught.value
    assert (
        failure.code,
        failure.field_path,
        failure.params,
        failure.owner_layer,
        failure.object_kind,
        failure.object_id,
    ) == (
        "invalid_value",
        "/interpretation/kind",
        {},
        "layer2",
        "sensor",
        "light_level",
    )


@pytest.mark.spec("CA4-193/S8")
def test_stability_union_window_and_stability():
    base = FusionRule(
        "f",
        (FactRef("room_signal.illuminance", ROOM),),
        FormulaStrategy("physical_evidence.weighted_evidence", {}),
        "occupancy.physical",
        ROOM,
    )
    for stability, kind in [
        (Window(3), "window"),
        (Stability(to_true=Window(4)), "stability"),
    ]:
        rule = FusionRule(
            base.fusion_id,
            base.inputs,
            base.strategy,
            base.produces,
            base.where,
            stability,
        )
        assert check_round_trip("fusion_rule", rule)["stability"]["kind"] == kind


@pytest.mark.spec("CA4-193/S10")
def test_location_set_uses_contract_order():
    location = Location("rooms", room_ids=frozenset({"z", "a"}))
    rule = FusionRule(
        "f",
        (FactRef("room_signal.illuminance", location),),
        FormulaStrategy("physical_evidence.weighted_evidence", {}),
        "occupancy.physical",
        location,
    )
    definition = check_round_trip("fusion_rule", rule)
    assert definition["where"]["room_ids"] == ["a", "z"]


def test_every_layer2_kind_and_union_member_round_trips():
    values = [
        ("room", Room("living", "living", "Living", 0)),
        ("opening", Opening("window", "living", "window")),
        ("person", Person("person_a", "resident", None)),
        (
            "actuator",
            ActuatorDefinition(
                "light",
                "light.living",
                ROOM,
                channels=(ActuatorChannel("on_off", "light", "light_state_v1", "ha_light_v1"),),
                hold_duration=Window(10),
            ),
        ),
        ("sensor", sensor(NumericInterpretation())),
        (
            "sensor",
            sensor(stage_mapping_interpretation({"on": True, "off": False}, default=False)),
        ),
        (
            "sensor",
            sensor(
                stage_bucket_interpretation((Bucket("low", 1), Bucket("high", None))),
                attribute=True,
            ),
        ),
    ]
    for kind, value in values:
        check_round_trip(kind, value)


@given(
    st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=12),
    st.integers(min_value=-10, max_value=10),
)
def test_generated_valid_rooms_round_trip(identifier, floor):
    check_round_trip("room", Room(identifier, identifier, "Room", floor))
