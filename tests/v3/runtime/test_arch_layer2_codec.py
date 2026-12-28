"""ARCH-1a: codec B covers Layer-2 stored objects and inputs."""

from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.actuator_staging import ActuatorDefaults
from custom_components.heima.v3.runtime.calendar_interpretation import (
    stage_calendar_interpretation,
    stage_keyword_classifier,
)
from custom_components.heima.v3.runtime.core_formula_bootstrap import (
    build_initial_core_unit_registry,
)
from custom_components.heima.v3.runtime.declared_context_staging import (
    DeclaredContextCalendarSource,
    GuestStayDefaults,
)
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FormulaStrategy,
    FusionRule,
    Stability,
    WeightedQuorumStrategy,
)
from custom_components.heima.v3.runtime.ha_inventory_snapshot import (
    DerivationAnswer,
    DerivationExclusion,
    DerivationKey,
    HaEntityRecord,
    HaInventorySnapshot,
    ReconciliationHold,
)
from custom_components.heima.v3.runtime.layer2_definition_json import (
    _staged_source_unit,
    decode_layer2_definition,
    decode_layer2_input,
    encode_layer2_definition,
    encode_layer2_input,
)
from custom_components.heima.v3.runtime.numeric_interpretation import (
    NumericInterpretation,
    UnitConversionRef,
    stage_quantitative_unit_contract,
)
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.person_staging import Person
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
    CalendarWindowReadBinding,
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    _canonical_definitions,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.zone_staging import Zone, ZoneRoleBinding


def _round_trip(kind: str, value: object) -> None:
    encoded = encode_layer2_definition(kind, value)
    restored = decode_layer2_definition(kind, encoded)
    assert restored == value
    assert canonical_json_bytes(encode_layer2_definition(kind, restored)) == canonical_json_bytes(
        encoded
    )


def _input_round_trip(name: str, value: object) -> None:
    encoded = encode_layer2_input(name, value)
    restored = decode_layer2_input(name, encoded)
    assert restored == value
    assert canonical_json_bytes(encode_layer2_input(name, restored)) == canonical_json_bytes(
        encoded
    )


@pytest.mark.parametrize(
    ("kind", "value"),
    (
        ("zone_role_binding", ZoneRoleBinding("thermal_envelope", "living")),
        (
            "declared_context_source",
            DeclaredContextCalendarSource("household.guest_stay", ("calendar.home",), ("guest",)),
        ),
        ("guest_stay_defaults", GuestStayDefaults(("living",))),
        ("derivation_exclusion", DerivationExclusion(DerivationKey("ha_area", "living"))),
        (
            "derivation_answer",
            DerivationAnswer(DerivationKey("ha_area", "living"), {"/display_name": "Living"}),
        ),
        ("reconciliation_hold", ReconciliationHold("room", "living", None, "staging_error", ())),
        (
            "reconciliation_hold",
            ReconciliationHold(
                "room",
                "living",
                encode_layer2_definition("room", Room("living", "living", "Living", 0)),
                "staging_error",
                (),
            ),
        ),
    ),
)
def test_arch_s1_new_object_kinds(kind, value):
    _round_trip(kind, value)


def test_arch_s1_calendar_sensor():
    interpretation = stage_calendar_interpretation(
        stage_keyword_classifier({"guest": ["visit", "friend"]}, ["guest"])
    )
    sensor = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("visits", CalendarWindowReadBinding("calendar.home")),
            interpretation,
        ),
        Location("casa"),
        "household.visit",
    )
    _round_trip("sensor", sensor)


def test_arch_s1_numeric_sensor_with_conversion_ref():
    unit = stage_quantitative_unit_contract(
        source_unit="deg",
        canonical_unit="rad",
        source_unit_authority="ha_state_metadata",
        conversion_ref=UnitConversionRef("angle.degrees_to_radians.v1", "1"),
        registry=build_initial_core_unit_registry(),
    )
    sensor = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("angle", StateReadBinding("sensor.angle")),
            NumericInterpretation(),
            unit_contract=unit,
            expected_unit="deg",
            staged_source_unit="deg",
        ),
        Location("casa"),
        "external.solar_elevation",
    )
    _round_trip("sensor", sensor)


@pytest.mark.parametrize(
    ("kind", "value"),
    (
        ("zone", Zone("living", "Living", frozenset({"b", "a"}))),
        ("person", Person("person.a", "resident", None)),
        ("actuator_defaults", ActuatorDefaults(Window(120))),
        (
            "fusion_rule",
            FusionRule(
                "direct",
                (FactRef("occupancy.physical", Location("casa")),),
                DirectStrategy(),
                "occupancy.physical",
                Location("casa"),
            ),
        ),
        (
            "fusion_rule",
            FusionRule(
                "weighted",
                (FactRef("occupancy.physical", Location("casa")),),
                WeightedQuorumStrategy({FactRef("occupancy.physical", Location("casa")): 1.0}),
                "occupancy.physical",
                Location("casa"),
            ),
        ),
        (
            "fusion_rule",
            FusionRule(
                "formula",
                (FactRef("occupancy.physical", Location("casa")),),
                FormulaStrategy("physical_evidence.weighted_evidence", {}),
                "occupancy.physical",
                Location("casa"),
            ),
        ),
    ),
)
def test_arch_s1_other_layer2_shapes(kind, value):
    _round_trip(kind, value)


def test_arch_s1_inputs():
    _input_round_trip("inventory_snapshot", HaInventorySnapshot())
    _input_round_trip("person_sources", (HAPersonSource("a", "person.a", 0),))
    _input_round_trip("generated_stability", {"fusion.a": Stability(Window(1))})


@given(st.lists(st.text(alphabet="abc", min_size=1, max_size=3), unique=True, max_size=5))
def test_arch_s1_inventory_property(ids):
    snapshot = HaInventorySnapshot(areas=tuple((key, None) for key in sorted(ids)))
    _input_round_trip("inventory_snapshot", snapshot)


@given(st.text(alphabet="abc", min_size=1, max_size=6))
def test_arch_s1_answer_property(source_id):
    _round_trip("derivation_answer", DerivationAnswer(DerivationKey("ha_area", source_id)))


@pytest.mark.parametrize("pointer", ("/display_name", "/floor", "/enclosure"))
def test_arch_s1_answer_accepts_each_declared_pointer(pointer):
    _round_trip(
        "derivation_answer",
        DerivationAnswer(DerivationKey("ha_area", "living"), {pointer: "value"}),
    )


@pytest.mark.parametrize(
    "field,id_field",
    (
        ("rooms", "room_id"),
        ("zones", "zone_id"),
        ("zone_roles", "role"),
        ("openings", "opening_id"),
        ("persons", "ha_person_id"),
        ("sensors", "sensor_id"),
        ("fusions", "fusion_id"),
        ("actuators", "actuator_id"),
        ("declared_context_sources", "fact_type"),
        ("person_sources", "ha_person_id"),
        ("derivation_answers", "key"),
        ("reconciliation_holds", "hold"),
        ("derivation_exclusions", "key"),
    ),
)
def test_arch_s10_canonical_sort_each_object_tuple(field, id_field):
    empty = RegistryDefinitions((), (), (), (), (), (), (), (), (), GuestStayDefaults(()))

    def item(identifier):
        if id_field == "key":
            return SimpleNamespace(key=SimpleNamespace(source="ha_area", source_id=identifier))
        if id_field == "hold":
            return SimpleNamespace(object_kind="room", object_id=identifier)
        return SimpleNamespace(**{id_field: identifier})

    input_rows = (item("z"), item("a"))
    result = _canonical_definitions(replace(empty, **{field: input_rows}))
    assert getattr(result, field) == (input_rows[1], input_rows[0])


def _invalid(kind: str, value: object, changes: dict, path: str) -> None:
    row = deepcopy(encode_layer2_definition(kind, value))
    target = row
    for member in changes.pop("at", ()):
        target = target[member]
    target.update(changes)
    with pytest.raises(StagingFailure) as failure:
        decode_layer2_definition(kind, row)
    assert (failure.value.code, failure.value.field_path) == ("invalid_value", path)


@pytest.mark.parametrize(
    ("kind", "value", "changes", "path"),
    (
        (
            "derivation_answer",
            DerivationAnswer(DerivationKey("ha_area", "a")),
            {"at": ("key",), "source": "floor"},
            "/key/source",
        ),
        (
            "derivation_answer",
            DerivationAnswer(DerivationKey("ha_area", "a")),
            {"at": ("values",), "/bad": "x"},
            "/values/~1bad",
        ),
        (
            "derivation_exclusion",
            DerivationExclusion(DerivationKey("ha_area", "a")),
            {"at": ("key",), "source": "bad"},
            "/key/source",
        ),
        (
            "derivation_exclusion",
            DerivationExclusion(DerivationKey("ha_area", "a")),
            {"at": ("key",), "source_id": ""},
            "/key/source_id",
        ),
        (
            "reconciliation_hold",
            ReconciliationHold("room", "a", None, "staging_error", ()),
            {"object_kind": "zone"},
            "/object_kind",
        ),
        (
            "reconciliation_hold",
            ReconciliationHold("room", "a", None, "staging_error", ()),
            {"object_id": ""},
            "/object_id",
        ),
        (
            "reconciliation_hold",
            ReconciliationHold("room", "a", None, "staging_error", ()),
            {"cause": "impact"},
            "/cause",
        ),
        (
            "reconciliation_hold",
            ReconciliationHold("room", "a", None, "staging_error", ()),
            {"consumers": [["room", "a"]]},
            "/consumers",
        ),
        (
            "reconciliation_hold",
            ReconciliationHold("room", "a", None, "staging_error", ()),
            {"held_definition": encode_layer2_definition("room", Room("b", "b", "B", 0))},
            "/held_definition/room_id",
        ),
    ),
)
def test_arch_s1_kind_post_checks(kind, value, changes, path):
    _invalid(kind, value, changes.copy(), path)


def test_arch_s1_hold_prefixes_nested_decode_failure():
    raw = encode_layer2_definition(
        "reconciliation_hold", ReconciliationHold("room", "a", None, "staging_error", ())
    )
    raw["held_definition"] = {
        **encode_layer2_definition("room", Room("a", "a", "A", 0)),
        "room_id": 1,
    }
    with pytest.raises(StagingFailure) as failure:
        decode_layer2_definition("reconciliation_hold", raw)
    assert (failure.value.code, failure.value.field_path) == (
        "invalid_type",
        "/held_definition/room_id",
    )


@pytest.mark.parametrize("name", ("areas", "floors", "devices", "persons", "entities"))
def test_arch_s1_inventory_order_checks(name):
    entity = HaEntityRecord(
        "sensor.a", None, None, "sensor", False, False, None, None, None, None, None
    )
    snapshot = HaInventorySnapshot(
        **{name: (entity, entity) if name == "entities" else (("a", None), ("a", None))}
    )
    with pytest.raises(StagingFailure) as failure:
        decode_layer2_input(
            "inventory_snapshot", encode_layer2_input("inventory_snapshot", snapshot)
        )
    assert (failure.value.code, failure.value.field_path) == ("invalid_value", f"/{name}/1")


def test_arch_s1_inventory_accepts_first_key_below_uppercase_letters():
    _input_round_trip("inventory_snapshot", HaInventorySnapshot(areas=(("!", None),)))


def test_arch_s1_person_source_order_check():
    sources = (HAPersonSource("b", "person.b", 0), HAPersonSource("a", "person.a", 0))
    with pytest.raises(StagingFailure) as failure:
        decode_layer2_input("person_sources", encode_layer2_input("person_sources", sources))
    assert (failure.value.code, failure.value.field_path) == ("invalid_value", "/1")


@pytest.mark.parametrize(
    ("binding", "authority", "contract_present", "units", "expected"),
    [
        (
            StateReadBinding("sensor.angle"),
            "ha_state_metadata",
            True,
            {"sensor.angle": "deg"},
            "deg",
        ),
        (
            AttributeReadBinding("sensor.angle", "bearing"),
            "ha_state_metadata",
            True,
            {"sensor.angle": "deg"},
            None,
        ),
        (
            StateReadBinding("sensor.angle"),
            "ha_state_metadata",
            False,
            {"sensor.angle": "deg"},
            None,
        ),
        (
            StateReadBinding("sensor.angle"),
            "declared_attribute_contract",
            True,
            {"sensor.angle": "deg"},
            None,
        ),
        (StateReadBinding("sensor.angle"), "ha_state_metadata", True, {}, None),
        (StateReadBinding("sensor.angle"), "ha_state_metadata", True, None, "declared"),
    ],
)
def test_arch_unit_selection_mcdc(binding, authority, contract_present, units, expected):
    sensor = SimpleNamespace(binding=binding, unit="declared")
    contract = SimpleNamespace(source_unit_authority=authority) if contract_present else None
    assert _staged_source_unit(sensor, contract, units) == expected
