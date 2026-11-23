"""Candidate Layer-2 Sensor definitions resolve identities and spatial references."""

from dataclasses import replace
from math import inf, nan

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.calendar_interpretation import (
    stage_calendar_interpretation,
    stage_keyword_classifier,
)
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.numeric_interpretation import (
    NumericInterpretation,
    RegisteredUnitConversion,
    UnitConversionRef,
    build_core_unit_conversion_registry,
    stage_quantitative_unit_contract,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
    CalendarWindowReadBinding,
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import (
    SensorDefinition,
    stage_sensor_candidates,
)
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.topology_staging import Opening, stage_topology
from custom_components.heima.v3.runtime.zone_staging import Zone, stage_zones
from tests.v3.support.sensor_staging import build_rooms as _rooms
from tests.v3.support.sensor_staging import mapped as _mapped
from tests.v3.support.sensor_staging import numeric as _numeric
from tests.v3.support.sensor_staging import stage as _stage


def test_cooking_heat_sources_use_distinct_boolean_room_claims():
    cooktop = SensorDefinition(
        _mapped("cooktop", "binary_sensor.cooktop"),
        Location("room", room_id="living"),
        "appliance.cooking_heat_source_active.cooktop",
    )
    oven = SensorDefinition(
        _mapped("oven", "binary_sensor.oven"),
        Location("room", room_id="living"),
        "appliance.cooking_heat_source_active.oven",
    )
    staged = _stage(cooktop, oven)
    assert {claim.fact_type for claim in staged.producers.state_claims} == {
        cooktop.fact_type,
        oven.fact_type,
    }
    assert all(contract.kind == "boolean" for contract in staged.value_contracts.values())
    renamed = replace(cooktop, sensor_input=_mapped("cooktop", "binary_sensor.renamed"))
    assert _stage(renamed).sensors[0].fact_type == cooktop.fact_type


@pytest.mark.parametrize(
    "fact_type,where",
    [
        ("appliance.cooking_heat_source_active", Location("room", room_id="living")),
        ("appliance.cooking_heat_source_active.oven", Location("room", room_id="living")),
        ("appliance.cooking_heat_source_active.cooktop", Location("casa")),
    ],
)
def test_cooking_heat_source_invalid_identity_or_scope_rejects(fact_type, where):
    sensor = SensorDefinition(_mapped("cooktop"), where, fact_type)
    with pytest.raises(ValueError, match="Cooking heat source"):
        _stage(sensor)


def test_cooking_heat_source_requires_boolean_value_contract():
    categorical = stage_sensor_input(
        StagedSensorRead("cooktop", StateReadBinding("sensor.cooktop")),
        stage_mapping_interpretation({"on": "active"}),
    )
    sensor = SensorDefinition(
        categorical,
        Location("room", room_id="living"),
        "appliance.cooking_heat_source_active.cooktop",
    )
    with pytest.raises(ValueError, match="Cooking heat source.*boolean"):
        _stage(sensor)


@settings(max_examples=20)
@given(st.sampled_from(("cooktop", "oven", "burner_a", "burner_b")))
def test_property_cooking_heat_suffix_uses_stable_sensor_id(sensor_id):
    sensor = SensorDefinition(
        _mapped(sensor_id, f"binary_sensor.{sensor_id}"),
        Location("room", room_id="living"),
        f"appliance.cooking_heat_source_active.{sensor_id}",
    )
    renamed = replace(sensor, sensor_input=_mapped(sensor_id, f"binary_sensor.renamed_{sensor_id}"))
    assert _stage(sensor).producers.state_claims == _stage(renamed).producers.state_claims


def test_sensor_semantic_fingerprint_excludes_presentation_and_tracks_read_policy():
    source = SensorDefinition(_mapped(), Location("room", room_id="living"), "light.enabled")
    first = _stage(source)
    original = first.semantic_fingerprints[source.sensor_id]
    assert len(original) == 64
    with pytest.raises(TypeError):
        first.semantic_fingerprints[source.sensor_id] = "altered"
    presentation = replace(
        source,
        display_name="Living light",
        device_id="ha-device",
        recovery_observation="observed",
    )
    assert _stage(presentation).semantic_fingerprints[source.sensor_id] == original
    assert (
        _stage(replace(source, reliability=0.5)).semantic_fingerprints[source.sensor_id] != original
    )
    assert (
        _stage(replace(source, max_source_age=Window(60))).semantic_fingerprints[source.sensor_id]
        != original
    )
    changed_read = replace(source, sensor_input=_mapped(entity_id="sensor.replaced"))
    assert _stage(changed_read).semantic_fingerprints[source.sensor_id] != original
    changed_mapping = replace(
        source,
        sensor_input=stage_sensor_input(
            source.sensor_input.read,
            stage_mapping_interpretation({"on": True}, default=True),
        ),
    )
    assert _stage(changed_mapping).semantic_fingerprints[source.sensor_id] != original


def test_sensor_semantic_fingerprint_tracks_resolved_zone_coverage():
    sensor = SensorDefinition(_mapped(), Location("zone", zone_id="ground"), "light.enabled")
    full = _stage(sensor, zone_rooms={"living", "bed"})
    reduced = _stage(sensor, zone_rooms={"living"})
    assert (
        full.semantic_fingerprints[sensor.sensor_id]
        != reduced.semantic_fingerprints[sensor.sensor_id]
    )


def test_numeric_sensor_fingerprint_tracks_conversion_version_and_bounds():
    def source(version):
        conversion = RegisteredUnitConversion(
            UnitConversionRef("fahrenheit_to_celsius", version),
            "°F",
            "°C",
            lambda value: (value - 32) * 5 / 9,
        )
        registry = build_core_unit_conversion_registry(frozenset({"°F", "°C"}), (conversion,))
        contract = stage_quantitative_unit_contract(
            source_unit="°F",
            canonical_unit="°C",
            source_unit_authority="ha_state_metadata",
            conversion_ref=conversion.ref,
            registry=registry,
        )
        sensor_input = stage_sensor_input(
            StagedSensorRead("temperature", StateReadBinding("sensor.temperature")),
            NumericInterpretation(),
            unit_contract=contract,
            expected_unit="°F",
            staged_source_unit="°F",
        )
        return SensorDefinition(
            sensor_input, Location("casa"), "lab.temperature", numeric_bounds=(-20, 50)
        )

    first = source("1")
    initial = _stage(first).semantic_fingerprints["temperature"]
    assert initial != _stage(source("2")).semantic_fingerprints["temperature"]
    assert (
        initial
        != _stage(replace(first, numeric_bounds=(-10, 50))).semantic_fingerprints["temperature"]
    )


def test_calendar_sensor_fingerprint_uses_normalized_keyword_meaning():
    def source(keyword):
        classifier = stage_keyword_classifier({"vacation": [keyword]}, ["vacation"])
        sensor_input = stage_sensor_input(
            StagedSensorRead("calendar", CalendarWindowReadBinding("calendar.home")),
            stage_calendar_interpretation(classifier),
        )
        return SensorDefinition(sensor_input, Location("casa"), "house.vacation")

    initial = _stage(source("Holiday")).semantic_fingerprints["calendar"]
    assert initial == _stage(source(" holiday ")).semantic_fingerprints["calendar"]
    assert initial != _stage(source("trip")).semantic_fingerprints["calendar"]


@settings(max_examples=20)
@given(
    st.lists(st.text(alphabet="abc", min_size=1, max_size=3), min_size=1, max_size=4, unique=True)
)
def test_property_mapping_order_does_not_change_sensor_semantics(keys):
    mapping = {key: f"category_{index}" for index, key in enumerate(keys)}
    reverse = dict(reversed(tuple(mapping.items())))
    read = StagedSensorRead("source", StateReadBinding("sensor.source"))
    first = SensorDefinition(
        stage_sensor_input(read, stage_mapping_interpretation(mapping)),
        Location("casa"),
        "lab.value",
    )
    second = replace(
        first, sensor_input=stage_sensor_input(read, stage_mapping_interpretation(reverse))
    )
    assert (
        _stage(first).semantic_fingerprints["source"]
        == _stage(second).semantic_fingerprints["source"]
    )


def test_two_sensors_may_read_distinct_paths_of_one_entity():
    left = SensorDefinition(
        _mapped("left", "sensor.same"), Location("room", room_id="living"), "light.enabled"
    )
    right_input = stage_sensor_input(
        StagedSensorRead("right", AttributeReadBinding("sensor.same", "mode")),
        stage_mapping_interpretation({"on": True}, default=False),
    )
    right = SensorDefinition(right_input, Location("room", room_id="living"), "light.mode")
    candidate = _stage(left, right)
    assert tuple(candidate.by_id) == ("left", "right")
    assert tuple(claim.fact_type for claim in candidate.producers.state_claims) == (
        "light.enabled",
        "light.mode",
    )


def test_recovery_power_evidence_requires_one_boolean_casa_state_sensor():
    first = SensorDefinition(
        _mapped("power_one"),
        Location("casa"),
        "power.available",
        recovery_observation="power_evidence",
    )
    assert _stage(first).by_id["power_one"] is first
    second = SensorDefinition(
        _mapped("power_two"), Location("casa"), "power.other", recovery_observation="power_evidence"
    )
    with pytest.raises(ValueError, match="one power-evidence"):
        _stage(first, second)


def test_recovery_observation_sensor_roles_reject_invalid_shapes():
    observed = SensorDefinition(
        _numeric(),
        Location("room", room_id="living"),
        "room.temperature",
        recovery_observation="observed",
    )
    assert _stage(observed).by_id[observed.sensor_id] is observed
    with pytest.raises(ValueError, match="Unknown Sensor recovery"):
        SensorDefinition(_mapped(), Location("casa"), "lab.value", recovery_observation="unknown")
    with pytest.raises(ValueError, match="boolean state at casa"):
        SensorDefinition(
            _mapped(),
            Location("room", room_id="living"),
            "lab.value",
            recovery_observation="power_evidence",
        )
    attribute_input = stage_sensor_input(
        StagedSensorRead("attribute_power", AttributeReadBinding("sensor.power", "present")),
        stage_mapping_interpretation({"on": True}, default=False),
    )
    with pytest.raises(ValueError, match="boolean state at casa"):
        SensorDefinition(
            attribute_input, Location("casa"), "lab.value", recovery_observation="power_evidence"
        )
    nonboolean_input = stage_sensor_input(
        StagedSensorRead("string_power", StateReadBinding("sensor.power")),
        stage_mapping_interpretation({"on": "present"}, default="absent"),
    )
    with pytest.raises(ValueError, match="boolean state at casa"):
        SensorDefinition(
            nonboolean_input, Location("casa"), "lab.value", recovery_observation="power_evidence"
        )
    with pytest.raises(ValueError, match="nonempty"):
        stage_mapping_interpretation({})
    with pytest.raises(ValueError, match="boolean or string"):
        stage_mapping_interpretation({}, default=None)


def test_two_sensors_on_same_readable_path_are_rejected():
    left = SensorDefinition(
        _mapped("left", "sensor.same"), Location("room", room_id="living"), "light.enabled"
    )
    right = SensorDefinition(
        _mapped("right", "sensor.same"), Location("room", room_id="living"), "light.mode"
    )
    with pytest.raises(ValueError, match="read path"):
        _stage(left, right)


def test_same_path_in_different_locations_is_still_one_readable_signal():
    left = SensorDefinition(
        _mapped("left", "sensor.same"), Location("room", room_id="living"), "light.enabled"
    )
    right = SensorDefinition(
        _mapped("right", "sensor.same"), Location("room", room_id="bed"), "light.mode"
    )
    with pytest.raises(ValueError, match="read path"):
        _stage(left, right)


def test_distinct_attributes_of_one_entity_are_distinct_readable_paths():
    def sensor(sensor_id, attribute, fact_type):
        return SensorDefinition(
            stage_sensor_input(
                StagedSensorRead(sensor_id, AttributeReadBinding("climate.room", attribute)),
                stage_mapping_interpretation({"on": True}, default=False),
            ),
            Location("room", room_id="living"),
            fact_type,
        )

    assert (
        len(
            _stage(
                sensor("left", "mode", "climate.mode"), sensor("right", "fan", "climate.fan")
            ).sensors
        )
        == 2
    )
    with pytest.raises(ValueError, match="read path"):
        _stage(sensor("left", "mode", "climate.mode"), sensor("right", "mode", "climate.fan"))


def test_two_calendar_sensors_on_one_calendar_path_are_rejected():
    classifier = stage_keyword_classifier({"vacation": ["holiday"]}, ["vacation"])

    def sensor(sensor_id, fact_type):
        return SensorDefinition(
            stage_sensor_input(
                StagedSensorRead(sensor_id, CalendarWindowReadBinding("calendar.home")),
                stage_calendar_interpretation(classifier),
            ),
            Location("casa"),
            fact_type,
        )

    with pytest.raises(ValueError, match="read path"):
        _stage(sensor("left", "calendar.vacation"), sensor("right", "calendar.holiday"))


@given(
    st.text(alphabet="abc", min_size=1, max_size=5), st.text(alphabet="abc", min_size=1, max_size=5)
)
def test_state_read_path_identity_property(left_entity, right_entity):
    left = SensorDefinition(_mapped("left", left_entity), Location("casa"), "light.enabled")
    right = SensorDefinition(_mapped("right", right_entity), Location("casa"), "light.mode")
    if left_entity == right_entity:
        with pytest.raises(ValueError, match="read path"):
            _stage(left, right)
    else:
        assert len(_stage(left, right).sensors) == 2


def test_same_fact_type_in_distinct_rooms_is_valid_but_same_pair_is_not():
    living = SensorDefinition(
        _mapped("living"), Location("room", room_id="living"), "light.enabled"
    )
    bed = SensorDefinition(_mapped("bed"), Location("room", room_id="bed"), "light.enabled")
    assert len(_stage(living, bed).producers.state_claims) == 2
    duplicate = SensorDefinition(
        _mapped("other"), Location("room", room_id="living"), "light.enabled"
    )
    with pytest.raises(ValueError, match="Duplicate static state producer"):
        _stage(living, duplicate)


def test_sensor_identity_is_unique_independently_of_fact_claim():
    first = SensorDefinition(_mapped("same"), Location("casa"), "fact.one")
    second = SensorDefinition(_mapped("same"), Location("casa"), "fact.two")
    with pytest.raises(ValueError, match="Duplicate Sensor id"):
        _stage(first, second)


def test_unknown_room_and_reserved_other_layer_fact_are_rejected():
    unknown = SensorDefinition(_mapped(), Location("room", room_id="attic"), "room.temperature")
    with pytest.raises(ValueError, match="room is not registered"):
        _stage(unknown)
    reserved = SensorDefinition(_mapped(), Location("casa"), "manual_hold.lifecycle")
    with pytest.raises(ValueError, match="Overlapping fact claims"):
        _stage(reserved)


@pytest.mark.parametrize("reliability", [-0.01, 1.01, True, nan, inf, 10**400])
def test_reliability_rejects_outside_or_nonfinite_values(reliability):
    with pytest.raises(ValueError, match="reliability"):
        SensorDefinition(_mapped(), Location("casa"), "fact.one", reliability=reliability)


def test_reliability_accepts_both_endpoints_and_interior():
    for reliability in (0.0, 0.85, 1.0):
        sensor = SensorDefinition(_mapped(), Location("casa"), "fact.one", reliability=reliability)
        assert _stage(sensor).by_id["sensor-a"].reliability == reliability


@pytest.mark.parametrize(
    ("opening", "where", "message"),
    [
        ((), Location("room", room_id="living"), "not registered"),
        (
            (Opening("window-1", "living", "passage", other_side="bed"),),
            Location("room", room_id="living"),
            "passage",
        ),
        (
            (Opening("window-1", "living", "window"),),
            Location("room", room_id="bed"),
            "Sensor room",
        ),
        (
            (Opening("window-1", "living", "window"),),
            Location("casa"),
            "Sensor room",
        ),
    ],
)
def test_related_opening_requires_existing_nonpassage_owner_room(opening, where, message):
    sensor = SensorDefinition(_mapped(), where, "window.contact", related_opening_id="window-1")
    with pytest.raises(ValueError, match=message):
        _stage(sensor, openings=opening)


def test_related_window_is_accepted_at_its_owner_room():
    sensor = SensorDefinition(
        _mapped(),
        Location("room", room_id="living"),
        "window.contact",
        related_opening_id="window-1",
    )
    opening = Opening("window-1", "living", "window")
    assert _stage(sensor, openings=(opening,)).by_id[sensor.sensor_id] == sensor


def test_spatial_candidates_must_share_one_staged_room_snapshot():
    rooms = _rooms()
    different_rooms = _rooms()
    sensor = SensorDefinition(_mapped(), Location("casa"), "fact.one")
    with pytest.raises(ValueError, match="share one Room inventory"):
        stage_sensor_candidates(
            (sensor,),
            rooms=rooms,
            zones=stage_zones((), (), rooms=different_rooms),
            topology=stage_topology((), rooms=rooms),
        )
    with pytest.raises(ValueError, match="share one Room inventory"):
        stage_sensor_candidates(
            (sensor,),
            rooms=rooms,
            zones=stage_zones((), (), rooms=rooms),
            topology=stage_topology((), rooms=different_rooms),
        )


def test_zone_scoped_sensor_resolves_only_from_staged_zone_inventory():
    rooms = _rooms()
    sensor = SensorDefinition(_mapped(), Location("zone", zone_id="sleep"), "fact.one")
    with pytest.raises(ValueError, match="zone is not registered"):
        stage_sensor_candidates(
            (sensor,),
            rooms=rooms,
            zones=stage_zones((), (), rooms=rooms),
            topology=stage_topology((), rooms=rooms),
        )
    staged = stage_sensor_candidates(
        (sensor,),
        rooms=rooms,
        zones=stage_zones((Zone("sleep", "Sleep", frozenset({"bed"})),), (), rooms=rooms),
        topology=stage_topology((), rooms=rooms),
    )
    assert staged.by_id[sensor.sensor_id] is sensor


def test_physical_evidence_requires_exact_namespace_scope_and_explicit_policy():
    valid = SensorDefinition(
        _mapped("pir_a"),
        Location("room", room_id="living"),
        "occupancy.evidence.motion.pir_a",
        physical_evidence_admission="corroborating",
        correlation_group="pir-bridge",
    )
    assert _stage(valid).by_id["pir_a"] == valid
    with pytest.raises(ValueError, match="admission"):
        _stage(SensorDefinition(_mapped("pir_a"), valid.where, valid.fact_type))
    with pytest.raises(ValueError, match="correlation group"):
        _stage(
            SensorDefinition(
                _mapped("pir_a"),
                valid.where,
                valid.fact_type,
                physical_evidence_admission="immediate",
                correlation_group="",
            )
        )
    with pytest.raises(ValueError, match="Location scope"):
        _stage(
            SensorDefinition(
                _mapped("pir_a"),
                Location("zone", zone_id="sleep"),
                valid.fact_type,
                physical_evidence_admission="immediate",
                correlation_group="pir",
            )
        )
    with pytest.raises(ValueError, match="stable Sensor id"):
        _stage(
            SensorDefinition(
                _mapped("pir_a"),
                valid.where,
                "occupancy.evidence.motion.other",
                physical_evidence_admission="immediate",
                correlation_group="pir",
            )
        )


def test_casa_occupancy_evidence_admits_explicit_policy():
    sensor = SensorDefinition(
        _mapped("camera"),
        Location("casa"),
        "occupancy.evidence.vision_person.camera",
        physical_evidence_admission="corroborating",
        correlation_group="camera",
    )
    assert _stage(sensor).by_id["camera"] is sensor


@pytest.mark.spec("CA4-204/S17")
def test_evidence_vacancy_defaults_required_and_other_sensors_reject_it():
    sensor = SensorDefinition(
        _mapped("pir"),
        Location("room", room_id="living"),
        "occupancy.evidence.motion.pir",
        physical_evidence_admission="immediate",
        correlation_group="pir",
    )
    assert _stage(sensor).by_id["pir"].physical_evidence_vacancy == "required"
    with pytest.raises(StagingFailure) as caught:
        _stage(
            SensorDefinition(
                _mapped("other"),
                Location("room", room_id="living"),
                "light.enabled",
                physical_evidence_vacancy="sufficient",
            )
        )
    assert (caught.value.code, caught.value.field_path) == (
        "invalid_value",
        "/physical_evidence_vacancy",
    )


def test_household_person_evidence_is_reserved_for_core_derivation():
    sensor = SensorDefinition(
        _mapped("camera"), Location("casa"), "presence.evidence.person.camera"
    )
    with pytest.raises(ValueError, match="core-derived"):
        _stage(sensor)


@pytest.mark.parametrize(
    ("admission", "group", "path"),
    [
        ("immediate", "bridge", "/physical_evidence_admission"),
        ("immediate", None, "/physical_evidence_admission"),
        (None, "bridge", "/correlation_group"),
    ],
)
def test_nonphysical_sensor_cannot_claim_evidence_policy(
    admission: str | None, group: str | None, path: str
):
    sensor = SensorDefinition(
        _mapped(),
        Location("casa"),
        "light.enabled",
        physical_evidence_admission=admission,  # type: ignore[arg-type]
        correlation_group=group,
    )
    with pytest.raises(StagingFailure, match="Non-evidence") as captured:
        _stage(sensor)
    assert (captured.value.code, captured.value.field_path) == ("invalid_value", path)


def test_age_gate_and_numeric_bounds_are_checked_at_staging():
    valid = SensorDefinition(
        _numeric(),
        Location("room", room_id="living"),
        "room.temperature",
        max_source_age=Window(30),
        numeric_bounds=(-20.0, 50.0),
    )
    assert _stage(valid).by_id["temperature"] == valid
    with pytest.raises(ValueError, match="Numeric bounds must be ordered"):
        SensorDefinition(_numeric(), valid.where, valid.fact_type, numeric_bounds=(2, 1))
    with pytest.raises(ValueError, match="finite non-boolean"):
        SensorDefinition(_numeric(), valid.where, valid.fact_type, numeric_bounds=(True, 1))
    with pytest.raises(ValueError, match="finite non-boolean"):
        SensorDefinition(_numeric(), valid.where, valid.fact_type, numeric_bounds=(0, 10**400))
    with pytest.raises(ValueError, match="NumericInterpretation"):
        SensorDefinition(_mapped(), valid.where, valid.fact_type, numeric_bounds=(0, 1))


def test_explicit_sensor_display_names_are_unique_within_location_only():
    first = SensorDefinition(
        _mapped("a"), Location("room", room_id="living"), "light.enabled", display_name=" Light "
    )
    second = SensorDefinition(
        _mapped("b"), Location("room", room_id="living"), "light.mode", display_name="LIGHT"
    )
    with pytest.raises(ValueError, match="Duplicate Sensor display name"):
        _stage(first, second)
    other_room = SensorDefinition(
        _mapped("b"), Location("room", room_id="bed"), "light.mode", display_name="LIGHT"
    )
    assert len(_stage(first, other_room).sensors) == 2


@given(count=st.integers(min_value=0, max_value=8))
@settings(max_examples=9)
def test_property_distinct_sensor_claims_remain_exactly_resolvable(count):
    sensors = tuple(
        SensorDefinition(_mapped(f"sensor-{index}"), Location("casa"), f"lab.value_{index}")
        for index in range(count)
    )
    candidate = _stage(*sensors)
    assert len(candidate.by_id) == len(candidate.producers.state_claims) == count
    assert frozenset(candidate.by_id) == frozenset(sensor.sensor_id for sensor in sensors)
