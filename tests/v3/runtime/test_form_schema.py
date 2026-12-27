"""Form schema is a projection of owner types and the installed core catalog."""

from dataclasses import asdict, dataclass, fields, replace

import pytest

from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.core_formula_bootstrap import (
    build_core_formula_registry,
)
from custom_components.heima.v3.runtime.form_schema import (
    FieldPresentation,
    SchemaReferences,
    form_schema,
)
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FormulaStrategy,
    FusionRule,
    PrecedenceStrategy,
    WeightedQuorumStrategy,
)
from custom_components.heima.v3.runtime.layer2_definition_json import (
    decode_layer2_definition,
    encode_layer2_definition,
)
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.physical_evidence_formula import (
    PhysicalEvidenceBinding,
)
from custom_components.heima.v3.runtime.reaction_guard_capabilities import (
    AMBIENT_DARK_BINDING_VERSION,
    OCCUPANCY_BINDING,
    validate_ambient_dark_binding,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from custom_components.heima.v3.runtime.staging_error import StagingFailure


def _field(fields_: tuple[FieldPresentation, ...], path: str) -> FieldPresentation:
    return next(item for item in fields_ if item.field_path == path)


@pytest.mark.spec("CA4-246/S12")
@pytest.mark.parametrize("installed", [False, True])
def test_opening_security_default_tracks_active_alarm_sensor(installed):
    sensor = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("alarm", StateReadBinding("alarm_control_panel.house")),
            stage_mapping_interpretation({"disarmed": "disarmed"}),
        ),
        Location("casa"),
        "security.alarm_mode",
    )
    refs = SchemaReferences(sensor_producers=(sensor,) if installed else ())
    binding = _field(form_schema("guard_profile", refs).fields, "/bindings").item_fields[0]
    variant = next(item for item in binding.variants if item.variant == "opening_security")
    assert variant.item_fields == ()
    assert variant.default["canonical_binding"] == {
        "occupancy": {
            "fact_type": "occupancy",
            "where": {"scope": "casa", "room_id": None, "zone_id": None, "room_ids": None},
        },
        "alarm_mode": {
            "fact_type": "security.alarm_mode",
            "where": {"scope": "casa", "room_id": None, "zone_id": None, "room_ids": None},
        }
        if installed
        else None,
    }


@pytest.mark.spec("CA4-246/S12")
@pytest.mark.parametrize(
    ("fact_type", "where"),
    [
        ("security.alarm_mode", Location("room", room_id="test_room")),
        ("other.mode", Location("casa")),
    ],
)
def test_opening_security_default_ignores_nonmatching_sensor(fact_type, where):
    sensor = SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("other", StateReadBinding("sensor.other")),
            stage_mapping_interpretation({"disarmed": "disarmed"}),
        ),
        where,
        fact_type,
    )
    binding = _field(
        form_schema("guard_profile", SchemaReferences(sensor_producers=(sensor,))).fields,
        "/bindings",
    ).item_fields[0]
    variant = next(item for item in binding.variants if item.variant == "opening_security")
    assert variant.default["canonical_binding"]["alarm_mode"] is None


@pytest.mark.spec("CA4-213/S7")
def test_every_schema_variant_tuple_has_unique_ids():
    kinds = (
        "room",
        "opening",
        "zone",
        "zone_role_binding",
        "person",
        "sensor",
        "fusion_rule",
        "actuator",
        "guard_profile",
        "declared_context_source",
        "guest_stay_defaults",
    )

    def walk(fields_: tuple[FieldPresentation, ...]) -> None:
        for field in fields_:
            variants = field.variants or ()
            ids = [variant.variant for variant in variants]
            assert len(ids) == len(set(ids)), (field.field_path, ids)
            if field.item_fields:
                walk(field.item_fields)
            for variant in variants:
                if variant.item_fields:
                    walk(variant.item_fields)

    for kind in kinds:
        walk(form_schema(kind).fields)


@pytest.mark.spec("CA4-198/S1")
@pytest.mark.spec("CA4-198/S3")
@pytest.mark.spec("CA4-198/S7")
@pytest.mark.spec("CA4-208/S7")
def test_purpose_templates_match_layer2_rules_and_filters():
    sensors = {item.template_id: item for item in form_schema("sensor").templates}
    assert sensors["layer2.occupancy_evidence"].picker.domains == ("binary_sensor",)
    assert sensors["layer2.occupancy_evidence"].picker.device_classes == (
        "motion",
        "occupancy",
        "presence",
    )
    assert sensors["layer2.environmental.pressure"].picker.device_classes == (
        "atmospheric_pressure",
        "pressure",
    )
    assert len(sensors) == 13
    assert sensors["layer2.attribute.weather.wind_speed"].picker.domains == ("weather",)
    assert sensors["layer2.attribute.weather.wind_speed"].picker.device_classes == ()
    assert sensors["layer2.attribute.weather.wind_speed"].slot == "wind"
    actuators = {item.template_id: item for item in form_schema("actuator").templates}
    assert actuators["layer2.channel.ha_light_v1"].picker.domains == ("light",)
    assert actuators["layer2.channel.ha_switch_v1"].picker.domains == ("switch",)
    assert (
        actuators["layer2.channel.ha_switch_v1"].question == "question.layer2.channel.ha_switch_v1"
    )
    assert form_schema("room").templates == ()


@pytest.mark.spec("CA4-248/S4")
@pytest.mark.spec("CA4-248/S5")
def test_template_slots_are_explicit_only_for_slot_prefills():
    sensors = {item.template_id: item for item in form_schema("sensor").templates}
    assert sensors["layer2.environmental.wind"].slot == "wind"
    assert sensors["layer2.attribute.weather.wind_speed"].slot == "wind"
    assert sensors["layer2.occupancy_evidence"].slot is None
    assert sensors["layer2.boolean_state"].slot is None
    assert all(item.slot is None for item in form_schema("actuator").templates)


@pytest.mark.spec("CA4-198/S4")
@pytest.mark.spec("CA4-213/S9")
@pytest.mark.parametrize(
    ("name", "has_default", "nullable", "initial", "expected"),
    [
        ("floor", False, False, None, (None, False, True)),
        ("floor", True, False, 0, (0, True, False)),
        ("unit", False, True, None, (None, True, False)),
        ("display_name", False, True, None, (None, True, False)),
        ("physical_evidence_admission", False, True, None, (None, False, False)),
        ("physical_evidence_vacancy", False, True, None, ("required", True, False)),
        ("reliability", False, False, None, (1.0, True, False)),
        ("recovery_observation", False, False, None, ("none", True, False)),
    ],
)
def test_field_classification_contract(name, has_default, nullable, initial, expected):
    from custom_components.heima.v3.runtime.form_schema import _classification

    assert (
        _classification(name, has_default=has_default, nullable=nullable, default=initial)
        == expected
    )


@pytest.mark.parametrize(
    ("has_default", "nullable", "required"),
    [(False, False, True), (True, False, False), (False, True, False)],
)
def test_required_field_mcdc(has_default, nullable, required):
    from custom_components.heima.v3.runtime.form_schema import _classification

    assert (
        _classification(
            "unconfigured_field",
            has_default=has_default,
            nullable=nullable,
            default=None,
        )[2]
        is required
    )


@pytest.mark.spec("CA4-213/S12")
def test_every_supported_definition_type_has_a_closed_presentation():
    kinds = (
        "room",
        "opening",
        "zone",
        "zone_role_binding",
        "person",
        "sensor",
        "fusion_rule",
        "actuator",
        "guard_profile",
        "declared_context_source",
        "guest_stay_defaults",
    )
    widgets = {
        "choice",
        "ha_picker",
        "text",
        "number",
        "boolean",
        "duration",
        "object",
        "list",
        "map",
        "variant",
    }

    def walk(fields_: tuple[FieldPresentation, ...]) -> None:
        for field in fields_:
            assert field.widget in widgets
            assert "*" not in field.field_path
            if field.item_fields is not None:
                walk(field.item_fields)
            for variant in field.variants or ():
                assert variant.widget in widgets
                if variant.item_fields is not None:
                    walk(variant.item_fields)

    for kind in kinds:
        schema = form_schema(kind)
        assert schema.object_kind == kind
        assert schema.fields
        walk(schema.fields)


@pytest.mark.spec("CA4-198/S4")
@pytest.mark.spec("CA4-198/S10")
@pytest.mark.spec("CA4-198/S11")
def test_choices_defaults_advanced_and_ha_pickers():
    room = form_schema("room")
    assert _field(room.fields, "/room_id").widget == "text"
    assert _field(room.fields, "/enclosure").choices == ("interior", "exterior")
    assert _field(room.fields, "/ha_area_id").picker.registry == "area"
    sensor = form_schema("sensor")
    assert _field(sensor.fields, "/fact_type").widget == "text"
    admission = _field(sensor.fields, "/physical_evidence_admission")
    assert not admission.required_decision and admission.default is None
    defaults = form_schema("actuator_defaults")
    assert _field(defaults.fields, "/hold_duration").default == {"seconds": 1800}
    vacancy = _field(sensor.fields, "/physical_evidence_vacancy")
    assert vacancy.choices == ("required", "sufficient")
    assert vacancy.default == "required"
    assert _field(sensor.fields, "/reliability").advanced
    for path in ("/max_source_age", "/numeric_bounds", "/unit", "/related_opening_id"):
        assert _field(sensor.fields, path).advanced, path
    assert _field(form_schema("actuator").fields, "/hold_duration").advanced
    assert not admission.advanced
    assert _field(form_schema("person").fields, "/ha_person_id").picker.registry == "person"


@pytest.mark.spec("CA4-212/S1")
@pytest.mark.spec("CA4-212/S2")
@pytest.mark.spec("CA4-212/S3")
def test_channel_catalog_is_one_composite_choice_per_adapter():
    channels = _field(form_schema("actuator").fields, "/channels")
    assert channels.widget == "list"
    assert channels.default == []
    choice = _field(channels.item_fields, "")
    assert choice.choices == ("ha_light_v1", "ha_switch_v1")
    assert choice.choice_values[0] == {
        "/channel_kind": "light",
        "/observable_state_contract_id": "light_state_v1",
        "/actuation_adapter_id": "ha_light_v1",
        "/controlled_channel": "light",
    }
    assert _field(channels.item_fields, "/hold_scope").default == "channel"


@pytest.mark.spec("CA4-212/S4")
def test_fusion_inputs_use_one_choice_without_indices():
    inputs = _field(form_schema("fusion_rule").fields, "/inputs")
    assert inputs.widget == "list"
    assert _field(inputs.item_fields, "").widget == "choice"
    assert tuple(field.field_path for field in inputs.item_fields) == ("",)
    assert all("*" not in field.field_path for field in inputs.item_fields)


@pytest.mark.spec("CA4-216/S1")
@pytest.mark.spec("CA4-216/S6")
@pytest.mark.spec("CA4-216/S9")
def test_reference_choices_identify_their_heima_kind():
    refs = SchemaReferences(
        room_ids=("living",),
        zone_ids=("upper",),
        opening_ids=("door",),
        fact_types=("house.dark",),
        fact_refs=(FactRef("house.dark", Location("room", room_id="living")),),
    )
    opening = form_schema("opening", refs).fields
    assert _field(opening, "/room_id").reference == "room"
    other = _field(opening, "/other_side")
    assert other.reference == "room" and other.choices == ("outside", "living")
    sensor = form_schema("sensor", refs).fields
    where = _field(sensor, "/where")
    by_scope = {variant.variant: variant.item_fields for variant in where.variants}
    assert _field(by_scope["room"], "/room_id").reference == "room"
    assert _field(by_scope["zone"], "/zone_id").reference == "zone"
    assert _field(_field(by_scope["rooms"], "/room_ids").item_fields, "").reference == "room"
    assert _field(sensor, "/related_opening_id").reference == "opening"
    assert _field(form_schema("actuator", refs).fields, "/opening_id").reference == "opening"
    fusion = form_schema("fusion_rule", refs).fields
    assert _field(_field(fusion, "/inputs").item_fields, "").reference == "state_producer"
    strategy = _field(fusion, "/strategy")
    weighted = next(v for v in strategy.variants if v.variant == "weighted_quorum_strategy")
    assert (
        _field(_field(weighted.item_fields, "/weights").item_fields, "/key").reference
        == "state_producer"
    )
    guard = form_schema("guard_profile", refs).fields
    bindings = _field(guard, "/bindings")
    ambient = next(v for v in bindings.item_fields[0].variants if v.variant == "ambient_dark")
    canonical = _field(ambient.item_fields, "/canonical_binding")
    assert _field(canonical.item_fields, "/fact_type").reference == "state_producer"
    declared = form_schema("declared_context_source", refs).fields
    assert _field(declared, "/fact_type").reference is None


def test_fusion_input_has_one_fact_ref_presentation():
    inputs = _field(form_schema("fusion_rule").fields, "/inputs")
    assert tuple(field.field_path for field in inputs.item_fields) == ("",)
    assert inputs.item_fields[0].widget == "choice"


def test_guard_capability_variants_follow_registry():
    from custom_components.heima.v3.runtime import (
        reaction_guard_capabilities as registry,
    )

    bindings = _field(form_schema("guard_profile").fields, "/bindings")
    assert (
        tuple(v.variant for v in bindings.item_fields[0].variants)
        == registry.ROUTINE_PERMITTED_CAPABILITIES
    )


@pytest.mark.spec("CA4-213/S1")
@pytest.mark.spec("CA4-213/S2")
@pytest.mark.spec("CA4-213/S4")
@pytest.mark.spec("CA4-213/S5")
@pytest.mark.spec("CA4-213/S7")
@pytest.mark.spec("CA4-214/S9")
def test_variants_match_canonical_tagged_and_optional_values():
    sensor = form_schema("sensor")
    binding = _field(sensor.fields, "/binding")
    assert {tuple(variant.match.items()) for variant in binding.variants} == {
        (("kind", "state_read_binding"),),
        (("kind", "attribute_read_binding"),),
        (("kind", "calendar_window_read_binding"),),
    }
    optional = _field(sensor.fields, "/max_source_age")
    assert {(variant.variant, tuple(variant.match.items())) for variant in optional.variants} == {
        ("null", ()),
        ("value", ()),
    }
    stability = _field(form_schema("fusion_rule").fields, "/stability")
    assert any(variant.match == {"kind": "window"} for variant in stability.variants)
    assert {variant.variant for variant in stability.variants} == {
        "null",
        "window",
        "stability",
    }
    interpretation = _field(sensor.fields, "/interpretation")
    assert {variant.variant for variant in interpretation.variants} == {
        "mapping_interpretation",
        "numeric_interpretation",
        "bucket_interpretation",
        "calendar_interpretation",
    }
    unit_contract = _field(sensor.fields, "/unit_contract")
    assert {variant.variant for variant in unit_contract.variants} == {"null", "value"}
    location = _field(sensor.fields, "/where")
    assert {variant.match["scope"] for variant in location.variants} == {
        "casa",
        "room",
        "zone",
        "rooms",
    }


@pytest.mark.spec("CA4-213/S3")
@pytest.mark.spec("CA4-213/S6")
@pytest.mark.spec("CA4-213/S7")
@pytest.mark.spec("CA4-213/S8")
def test_map_scalar_variants_location_members_and_fixed_tuple():
    sensor = form_schema("sensor", SchemaReferences(room_ids=("living", "kitchen")))
    interpretation = _field(sensor.fields, "/interpretation")
    mapping = next(
        item for item in interpretation.variants if item.variant == "mapping_interpretation"
    )
    state_map = _field(mapping.item_fields, "/mapping")
    assert state_map.widget == "map"
    assert _field(state_map.item_fields, "").widget == "variant"
    fallback = _field(mapping.item_fields, "/default")
    assert {variant.variant for variant in fallback.variants} == {
        "boolean",
        "string",
        "no_default",
    }
    location = _field(sensor.fields, "/where")
    rooms = next(item for item in location.variants if item.variant == "rooms")
    assert rooms.default == {
        "scope": "rooms",
        "room_id": None,
        "zone_id": None,
        "room_ids": [],
    }
    assert _field(_field(rooms.item_fields, "/room_ids").item_fields, "").choices == (
        "living",
        "kitchen",
    )
    bounds = _field(sensor.fields, "/numeric_bounds")
    assert bounds.widget == "variant" and bounds.length == 2
    assert next(item for item in bounds.variants if item.variant == "value").default == [None, None]


@pytest.mark.spec("CA4-213/S12")
def test_future_unmapped_definition_type_fails_closed():
    from custom_components.heima.v3.runtime.form_schema import _object_fields

    @dataclass(frozen=True)
    class FutureDefinition:
        data: bytes

    with pytest.raises(TypeError, match="Unmapped definition type"):
        _object_fields(FutureDefinition, SchemaReferences())


@pytest.mark.spec("CA4-213/S3")
@pytest.mark.spec("CA4-214/S1")
@pytest.mark.spec("CA4-214/S2")
@pytest.mark.spec("CA4-214/S8")
def test_formula_variants_follow_registration_and_configuration_fields():
    strategy = _field(form_schema("fusion_rule").fields, "/strategy")
    variants = {variant.variant: variant for variant in strategy.variants}
    registration = build_core_formula_registry().freeze()
    assert set(registration) <= set(variants)
    hysteresis = variants["numeric.hysteresis_condition.v1"]
    assert hysteresis.match == {
        "kind": "formula_strategy",
        "formula_id": "numeric.hysteresis_condition.v1",
    }
    assert hysteresis.default == {
        "kind": "formula_strategy",
        "formula_id": "numeric.hysteresis_condition.v1",
        "configuration": {
            "source_unit": None,
            "direction": None,
            "entry_threshold": None,
            "exit_threshold": None,
        },
    }
    configuration = _field(hysteresis.item_fields, "/configuration")
    assert all(field.required_decision for field in configuration.item_fields)
    assert _field(configuration.item_fields, "/direction").choices == ("above", "below")
    weighted = variants["physical_evidence.weighted_evidence"]
    bindings = _field(_field(weighted.item_fields, "/configuration").item_fields, "/bindings")
    assert bindings.widget == "list" and bindings.default == []
    assert _field(bindings.item_fields, "/role").choices == ("primary", "supporting")


@pytest.mark.spec("CA4-214/S7")
def test_registered_formula_configuration_types_match_compilers():
    configurations = {
        "numeric.difference.v1": {"source_unit": "lx"},
        "numeric.hysteresis_condition.v1": {
            "source_unit": "lx",
            "direction": "below",
            "entry_threshold": 10.0,
            "exit_threshold": 20.0,
        },
        "physical_evidence.weighted_evidence": {
            "bindings": (PhysicalEvidenceBinding(0, "primary", 1.0, 1.0, True),),
            "true_threshold": 1.0,
            "false_threshold": 1.0,
        },
        "environment.solar_incidence.v1": {
            "opening_id": "window",
            "solar_binding_id": "solar",
            "mode": "geometry_proxy",
        },
    }
    for formula_id, config in configurations.items():
        formula = build_core_formula_registry().resolve(formula_id)
        assert formula.configuration_type is not None
        assert {field.name for field in fields(formula.configuration_type)} == set(config)
        instance = formula.configuration_type(**config)
        assert formula.compile_configuration(asdict(instance)) is not None


@pytest.mark.spec("CA4-214/S7")
@pytest.mark.spec("CA4-214/S8")
def test_new_formula_variant_follows_registration_without_layer8_vocabulary():
    existing = build_core_formula_registry().resolve("numeric.difference.v1")
    new = replace(existing, formula_id="future.formula.v1", configuration_type=None)
    strategy = _field(
        form_schema("fusion_rule", SchemaReferences(formulas=(new,))).fields,
        "/strategy",
    )
    variant = next(item for item in strategy.variants if item.variant == "future.formula.v1")
    assert variant.match == {
        "kind": "formula_strategy",
        "formula_id": "future.formula.v1",
    }
    assert variant.default == {
        "kind": "formula_strategy",
        "formula_id": "future.formula.v1",
        "configuration": None,
    }


@pytest.mark.spec("CA4-214/S3")
@pytest.mark.spec("CA4-214/S5")
@pytest.mark.spec("CA4-214/S6")
def test_non_string_mapping_round_trip_and_duplicate_key_error():
    where = Location("room", room_id="living")
    first = FactRef("living.a", where)
    second = FactRef("living.b", where)
    for strategy in (
        WeightedQuorumStrategy({second: 0.5, first: 0.25}),
        PrecedenceStrategy(),
    ):
        rule = FusionRule("rule", (first, second), strategy, "living.result", where)
        encoded = encode_layer2_definition("fusion_rule", rule)
        decoded = decode_layer2_definition("fusion_rule", encoded)
        assert encode_layer2_definition("fusion_rule", decoded) == encoded
        if isinstance(strategy, WeightedQuorumStrategy):
            rows = encoded["strategy"]["weights"]
            assert [row["key"]["fact_type"] for row in rows] == ["living.a", "living.b"]
            encoded["strategy"]["weights"].append(rows[0])
            with pytest.raises(StagingFailure) as error:
                decode_layer2_definition("fusion_rule", encoded)
            assert error.value.field_path == "/strategy/weights/2/key"


def test_non_string_mapping_rejects_noncanonical_row_order():
    where = Location("room", room_id="living")
    first = FactRef("living.a", where)
    second = FactRef("living.b", where)
    rule = FusionRule(
        "rule",
        (first, second),
        WeightedQuorumStrategy({first: 0.5, second: 0.25}),
        "living.result",
        where,
    )
    encoded = encode_layer2_definition("fusion_rule", rule)
    encoded["strategy"]["weights"].reverse()
    with pytest.raises(StagingFailure) as error:
        decode_layer2_definition("fusion_rule", encoded)
    assert error.value.code == "invalid_value"
    assert error.value.field_path == "/strategy/weights/1/key"


@pytest.mark.spec("CA4-213/S10")
def test_unknown_variant_member_reports_its_canonical_field_path():
    where = Location("room", room_id="living")
    source = FactRef("living.a", where)
    rule = FusionRule("rule", (source,), DirectStrategy(), "living.result", where)
    encoded = encode_layer2_definition("fusion_rule", rule)
    encoded["strategy"]["min_available"] = 1
    with pytest.raises(StagingFailure) as error:
        decode_layer2_definition("fusion_rule", encoded)
    assert error.value.field_path == "/strategy/min_available"


@pytest.mark.spec("CA4-213/S11")
def test_guard_fact_type_choices_follow_active_fact_types():
    where = Location("room", room_id="living")
    source = FactRef("light.level", where)
    below = FusionRule(
        "below",
        (source,),
        FormulaStrategy("numeric.hysteresis_condition.v1", {"direction": "below"}),
        "living.dark",
        where,
    )
    above = FusionRule(
        "above",
        (source,),
        FormulaStrategy("numeric.hysteresis_condition.v1", {"direction": "above"}),
        "living.bright",
        where,
    )
    schema = form_schema(
        "guard_profile",
        SchemaReferences(
            fact_types=("sensor.dark", "living.dark", "living.bright"),
            fusion_producers=(
                (below, FactValueContract("boolean")),
                (above, FactValueContract("boolean")),
            ),
        ),
    )
    bindings = _field(schema.fields, "/bindings")
    ambient, occupancy = bindings.item_fields[0].variants[:2]
    canonical = _field(ambient.item_fields, "/canonical_binding")
    fact_type = _field(canonical.item_fields, "/fact_type")
    assert fact_type.choices == ("living.dark",)
    assert fact_type.required_decision
    assert occupancy.default["canonical_binding"] == {
        "fact_type": OCCUPANCY_BINDING["fact_type"],
        "where": OCCUPANCY_BINDING["where"],
    }


@pytest.mark.spec("CA4-209/S16")
@pytest.mark.spec("CA4-209/S4")
@pytest.mark.spec("CA4-209/S1")
def test_quiet_hours_variant_requires_boolean_casa_producer():
    refs = SchemaReferences(
        state_producers=(
            (
                FactRef("quiet_hours.active", Location("casa")),
                FactValueContract("boolean"),
            ),
            (FactRef("other.boolean", Location("casa")), FactValueContract("boolean")),
            (
                FactRef("quiet_hours.active", Location("room", room_id="living")),
                FactValueContract("boolean"),
            ),
        )
    )
    binding = _field(form_schema("guard_profile", refs).fields, "/bindings").item_fields[0]
    quiet = next(v for v in binding.variants if v.variant == "quiet_hours.v1")
    fact = _field(quiet.item_fields, "/canonical_binding/fact_type")
    assert fact.choices == ("quiet_hours.active",)
    assert fact.requirement.fact_type == "quiet_hours.active"
    assert fact.requirement.value_contract == FactValueContract("boolean")
    assert fact.requirement.location_kinds == frozenset({"casa"})
    assert fact.requirement.fusion is None
    assert quiet.default["canonical_binding"]["where"]["scope"] == "casa"
    assert form_schema("sensor").templates[1].template_id == "layer2.boolean_state"


@pytest.mark.spec("CA4-209/S1")
@pytest.mark.parametrize(
    ("fact_type", "where", "contract", "expected"),
    [
        (
            "quiet_hours.active",
            Location("casa"),
            FactValueContract("boolean"),
            ("quiet_hours.active",),
        ),
        ("other.boolean", Location("casa"), FactValueContract("boolean"), ()),
        (
            "quiet_hours.active",
            Location("room", room_id="living"),
            FactValueContract("boolean"),
            (),
        ),
        (
            "quiet_hours.active",
            Location("casa"),
            FactValueContract("numeric", canonical_unit="lx"),
            (),
        ),
    ],
)
def test_quiet_choice_conditions_each_control_inclusion(fact_type, where, contract, expected):
    refs = SchemaReferences(state_producers=((FactRef(fact_type, where), contract),))
    binding = _field(form_schema("guard_profile", refs).fields, "/bindings").item_fields[0]
    quiet = next(v for v in binding.variants if v.variant == "quiet_hours.v1")
    assert _field(quiet.item_fields, "/canonical_binding/fact_type").choices == expected


def test_ambient_dark_requirement_only_offers_matching_fusion_outputs(monkeypatch):
    where = Location("room", room_id="living")
    source = FactRef("light.level", where)
    strategy = "numeric.hysteresis_condition.v1"
    below = FusionRule(
        "below",
        (source,),
        FormulaStrategy(strategy, {"direction": "below"}),
        "living.dark",
        where,
    )
    above = FusionRule(
        "above",
        (source,),
        FormulaStrategy(strategy, {"direction": "above"}),
        "living.bright",
        where,
    )
    refs = SchemaReferences(
        fact_types=(
            "sensor.dark",
            "binary_sensor.dark",
            "living.dark",
            "living.bright",
        ),
        fusion_producers=(
            (below, FactValueContract("boolean")),
            (above, FactValueContract("boolean")),
        ),
    )
    binding = _field(form_schema("guard_profile", refs).fields, "/bindings").item_fields[0]
    assert binding.widget == "variant"
    assert [v.variant for v in binding.variants] == [
        "ambient_dark",
        "occupancy",
        "opening_security",
        "precipitation",
        "quiet_hours.v1",
        "wind",
    ]
    ambient, occupancy = binding.variants[:2]
    assert ambient.match == {"/capability/capability_id": "ambient_dark"}
    assert ambient.default["capability"]["version"] == AMBIENT_DARK_BINDING_VERSION
    fact = _field(_field(ambient.item_fields, "/canonical_binding").item_fields, "/fact_type")
    assert fact.choices == ("living.dark",)
    assert fact.reference == "state_producer"
    assert fact.requirement.fact_type is None
    assert fact.requirement.value_contract == FactValueContract("boolean")
    assert fact.requirement.location_kinds == frozenset({"room", "zone", "casa"})
    assert fact.requirement.slot is None
    assert fact.requirement.fusion.strategy_id == strategy
    assert fact.requirement.fusion.parameters == {"direction": "below"}
    assert fact.requirement.fusion.input_slots == ("illuminance",)
    assert occupancy.item_fields == ()
    monkeypatch.setattr(
        "custom_components.heima.v3.runtime.reaction_guard_capabilities.AMBIENT_DARK_BINDING_VERSION",
        "test-version",
    )
    changed = _field(form_schema("guard_profile", refs).fields, "/bindings").item_fields[0]
    changed_ambient = next(v for v in changed.variants if v.variant == "ambient_dark")
    assert changed_ambient.default["capability"]["version"] == "test-version"
    with pytest.raises(StagingFailure, match="ambient_dark needs version 1"):
        validate_ambient_dark_binding(
            {
                "capability_id": "ambient_dark",
                "version": AMBIENT_DARK_BINDING_VERSION,
                "fact_type": "living.dark",
                "where": {"scope": "room", "room_id": "living"},
            },
            "/bindings/0/canonical_binding",
            where,
            None,
        )


@pytest.mark.spec("CA4-246/S16")
def test_weather_guard_shape_requirements_and_empty_limit():
    binding = _field(form_schema("guard_profile").fields, "/bindings").item_fields[0]
    assert "privacy" not in {variant.variant for variant in binding.variants}
    for capability_id in ("wind", "precipitation"):
        capability = next(item for item in binding.variants if item.variant == capability_id)
        shapes = _field(capability.item_fields, "/canonical_binding")
        assert shapes.widget == "variant"
        reading, hazard = shapes.variants
        assert reading.match == {"/kind": "reading"}
        assert hazard.match == {"/kind": "hazard_state"}
        assert reading.default["limit"] is None
        assert _field(reading.item_fields, "/limit").required_decision
        requirement = _field(reading.item_fields, "/fact_type").requirement
        assert requirement.value_contract == {"kind": "numeric"}
        assert requirement.slot == capability_id
        assert requirement.location_kinds == frozenset({"casa"})
        hazard_requirement = _field(hazard.item_fields, "/fact_type").requirement
        assert hazard_requirement.fact_type == f"environment.{capability_id}_hazard"
        assert hazard_requirement.value_contract == FactValueContract("boolean")
        assert hazard_requirement.fusion.parameters == {"direction": "above"}
