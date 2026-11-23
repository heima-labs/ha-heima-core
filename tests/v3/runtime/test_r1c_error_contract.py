"""Public Sensor staging error metadata, independent of log messages."""

from dataclasses import replace

import pytest

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.change_set_staging import decode_change_set
from custom_components.heima.v3.runtime.core_solar_sensors import (
    core_solar_sensor_definitions,
    solar_angle_conversion,
)
from custom_components.heima.v3.runtime.mapping_interpretation import (
    stage_mapping_interpretation,
)
from custom_components.heima.v3.runtime.numeric_interpretation import (
    build_core_unit_conversion_registry,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import (
    SensorCandidate,
    SensorDefinition,
    stage_sensor_candidates,
)
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.topology_staging import Opening, stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones
from tests.v3.support.sensor_staging import build_rooms, mapped, numeric, stage


def _sensor(sensor_id="sensor-a", **changes):
    return replace(
        SensorDefinition(mapped(sensor_id), Location("casa"), "light.enabled"),
        **changes,
    )


def _broken(value, **changes):
    for key, replacement in changes.items():
        object.__setattr__(value, key, replacement)
    return value


def _failure(action, code, path, params=None, identity=None):
    with pytest.raises(StagingFailure) as caught:
        action()
    failure = caught.value
    assert (failure.code, failure.field_path, failure.params) == (
        code,
        path,
        params or {},
    )
    if identity is not None:
        assert (failure.owner_layer, failure.object_kind, failure.object_id) == identity


@pytest.mark.parametrize(
    ("action", "code", "path", "params"),
    [
        (
            lambda: _sensor(where=_broken(Location("casa"), scope="other")),
            "invalid_value",
            "/where",
            {},
        ),
        (lambda: _sensor(fact_type="bad*"), "invalid_value", "/fact_type", {}),
        (lambda: _sensor(device_id=""), "required", "/device_id", {}),
        (lambda: _sensor(device_id="\ud800"), "invalid_value", "/device_id", {}),
        (lambda: _sensor(related_opening_id=""), "required", "/related_opening_id", {}),
        (
            lambda: _sensor(expected_device_class=""),
            "required",
            "/expected_device_class",
            {},
        ),
        (
            lambda: _sensor(expected_state_class=""),
            "required",
            "/expected_state_class",
            {},
        ),
        (lambda: _sensor(display_name=" "), "required", "/display_name", {}),
        (
            lambda: _sensor(display_name="x" * 65),
            "out_of_range",
            "/display_name",
            {"max": 64},
        ),
        (
            lambda: _sensor(recovery_observation="other"),
            "invalid_value",
            "/recovery_observation",
            {},
        ),
        (lambda: _sensor(reliability=True), "invalid_type", "/reliability", {}),
        (lambda: _sensor(reliability=float("nan")), "invalid_type", "/reliability", {}),
        (
            lambda: _sensor(reliability=2),
            "out_of_range",
            "/reliability",
            {"min": 0, "max": 1},
        ),
        (
            lambda: _sensor(max_source_age=_broken(Window(5), seconds=0)),
            "invalid_value",
            "/max_source_age",
            {},
        ),
        (
            lambda: _sensor(numeric_bounds=(1, 2)),
            "invalid_value",
            "/numeric_bounds",
            {},
        ),
        (
            lambda: _sensor(sensor_input=numeric(), numeric_bounds=(True, 2)),
            "invalid_type",
            "/numeric_bounds",
            {},
        ),
        (
            lambda: _sensor(sensor_input=numeric(), numeric_bounds=(2, 1)),
            "out_of_range",
            "/numeric_bounds",
            {},
        ),
    ],
)
def test_definition_codes_paths_and_params(action, code, path, params):
    _failure(action, code, path, params)


def _evidence(sensor_id="pir", **changes):
    return replace(
        _sensor(
            sensor_id,
            where=Location("room", room_id="living"),
            fact_type=f"occupancy.evidence.motion.{sensor_id}",
            physical_evidence_admission="immediate",
            correlation_group="bridge",
        ),
        **changes,
    )


@pytest.mark.parametrize(
    ("action", "code", "path", "identity"),
    [
        (
            lambda: stage(_sensor(fact_type="presence.household")),
            "unsupported",
            "/fact_type",
            "sensor-a",
        ),
        (lambda: stage(_sensor(), _sensor()), "duplicate", "/sensor_id", "sensor-a"),
        (
            lambda: stage(
                _sensor(),
                _sensor("other", sensor_input=mapped("other", "sensor.sensor-a")),
            ),
            "duplicate",
            "/entity_id",
            "other",
        ),
        (
            lambda: stage(_sensor(physical_evidence_admission="immediate")),
            "invalid_value",
            "/physical_evidence_admission",
            "sensor-a",
        ),
        (
            lambda: stage(_sensor(correlation_group="bridge")),
            "invalid_value",
            "/correlation_group",
            "sensor-a",
        ),
        (
            lambda: stage(_sensor(fact_type="presence.evidence.person.sensor-a")),
            "unsupported",
            "/fact_type",
            "sensor-a",
        ),
        (
            lambda: stage(_evidence(fact_type="occupancy.evidence.motion.other")),
            "invalid_value",
            "/fact_type",
            "pir",
        ),
        (
            lambda: stage(
                _evidence(where=Location("zone", zone_id="ground")),
                zone_rooms={"living"},
            ),
            "invalid_value",
            "/where",
            "pir",
        ),
        (
            lambda: stage(_evidence(physical_evidence_admission=None)),
            "required",
            "/physical_evidence_admission",
            "pir",
        ),
        (
            lambda: stage(_evidence(correlation_group=None)),
            "required",
            "/correlation_group",
            "pir",
        ),
        (
            lambda: stage(_evidence(correlation_group="")),
            "required",
            "/correlation_group",
            "pir",
        ),
        (
            lambda: stage(_sensor(related_opening_id="missing")),
            "unknown_reference",
            "/related_opening_id",
            "sensor-a",
        ),
        (
            lambda: stage(
                _sensor(related_opening_id="passage"),
                openings=(Opening("passage", "living", "passage", None, "bed"),),
            ),
            "invalid_value",
            "/related_opening_id",
            "sensor-a",
        ),
        (
            lambda: stage(
                _sensor(where=Location("room", room_id="bed"), related_opening_id="window"),
                openings=(Opening("window", "living", "window", "east"),),
            ),
            "conflict",
            "/related_opening_id",
            "sensor-a",
        ),
        (
            lambda: stage(
                _sensor(display_name="Lamp"),
                _sensor("other", fact_type="light.mode", display_name=" lamp "),
            ),
            "duplicate",
            "/display_name",
            "other",
        ),
        (
            lambda: stage(_sensor(fact_type="appliance.cooking_heat_source_active")),
            "invalid_value",
            "/fact_type",
            "sensor-a",
        ),
        (
            lambda: stage(_sensor(fact_type="appliance.cooking_heat_source_active.sensor-a")),
            "invalid_value",
            "/where",
            "sensor-a",
        ),
    ],
)
def test_staged_codes_paths_and_identity(action, code, path, identity):
    _failure(action, code, path, identity=("layer2", "sensor", identity))


def test_cooking_heat_value_contract_path_and_identity():
    categorical = stage_sensor_input(
        StagedSensorRead("sensor-a", StateReadBinding("sensor.sensor-a")),
        stage_mapping_interpretation({"on": "on"}, default="off"),
    )
    _failure(
        lambda: stage(
            _sensor(
                sensor_input=categorical,
                where=Location("room", room_id="living"),
                fact_type="appliance.cooking_heat_source_active.sensor-a",
            )
        ),
        "invalid_value",
        "/mapping",
        identity=("layer2", "sensor", "sensor-a"),
    )


@pytest.mark.parametrize(
    ("changes", "path"),
    [
        ({"fact_type": "appliance.cooking_heat_source_active.other"}, "/fact_type"),
        ({"fact_type": "appliance.cooking_heat_source_active"}, "/fact_type"),
        (
            {
                "fact_type": "appliance.cooking_heat_source_active.sensor-a",
                "where": Location("casa"),
            },
            "/where",
        ),
    ],
)
def test_cooking_heat_identity_and_location_paths(changes, path):
    _failure(
        lambda: stage(_sensor(**changes)),
        "invalid_value",
        path,
        identity=("layer2", "sensor", "sensor-a"),
    )


def test_invalid_numeric_value_contract_is_bound_to_sensor():
    source = _broken(numeric(), unit_contract=None)
    _failure(
        lambda: stage(_sensor("temperature", sensor_input=source, fact_type="room.temperature")),
        "required",
        None,  # numeric Sensors are not authored through a change set; no payload field
        identity=("layer2", "sensor", "temperature"),
    )


def test_definition_failure_revalidated_during_stage_keeps_sensor_identity():
    broken = _broken(_sensor(), device_id="")
    _failure(
        lambda: stage(broken),
        "required",
        "/device_id",
        identity=("layer2", "sensor", "sensor-a"),
    )


@pytest.mark.parametrize(
    ("sensor", "expected"),
    [
        (_sensor(), "df026b53edff1395c31cc0daf63b30eb40c1ad817db971264904166f5d1f1036"),
        (
            _sensor("temperature", sensor_input=numeric(), fact_type="room.temperature"),
            "a12222e1f77f631283bac6c84e3a955ff080dc9ebe146749c70361a55c953f0a",
        ),
        (
            _sensor(where=Location("room", room_id="living")),
            "cee90696b0412a1945155a239aad26f1925bd8d5fc8ba88719039c747170e704",
        ),
    ],
)
def test_sensor_semantic_fingerprint_is_stable(sensor, expected):
    assert stage(sensor).semantic_fingerprints[sensor.sensor_id] == expected


def test_power_evidence_duplicate_and_definition_path():
    power = _sensor("power", recovery_observation="power_evidence")
    _failure(
        lambda: stage(power, _sensor("other", recovery_observation="power_evidence")),
        "duplicate",
        "/recovery_observation",
        identity=("layer2", "sensor", "other"),
    )
    _failure(
        lambda: _sensor(
            where=Location("room", room_id="living"),
            recovery_observation="power_evidence",
        ),
        "invalid_value",
        "/recovery_observation",
    )


def test_core_solar_pair_errors_have_closed_metadata():
    units = build_core_unit_conversion_registry(
        frozenset({"deg", "rad"}), (solar_angle_conversion(),)
    )
    pair = core_solar_sensor_definitions(units)
    rooms = build_rooms()
    zones = stage_zones((), (), rooms=rooms)
    topology = stage_topology((), rooms=rooms)

    def run(sensors=None, fingerprint=None):
        return stage_sensor_candidates(
            (),
            rooms=rooms,
            zones=zones,
            topology=topology,
            core_solar_sensors=sensors,
            solar_observer_fingerprint=fingerprint,
        )

    _failure(lambda: run(fingerprint="0" * 64), "conflict", None)
    _failure(lambda: run(sensors=(pair[0],), fingerprint="0" * 64), "invalid_value", None)
    _failure(lambda: run(sensors=pair, fingerprint="bad"), "invalid_value", None)
    _failure(lambda: run(sensors=pair, fingerprint="G" * 64), "invalid_value", None)
    staged = run(sensors=pair, fingerprint="a" * 64)
    assert set(staged.by_id) == {"solar_elevation", "solar_azimuth"}
    assert all(len(value) == 64 for value in staged.semantic_fingerprints.values())


def test_sensor_candidate_requires_staging():
    with pytest.raises(TypeError):
        SensorCandidate()


def test_decode_binds_sensor_failure_to_its_edit():
    edit = {
        "owner_layer": "layer2",
        "object_kind": "sensor",
        "object_id": "pir",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": {
            "sensor_id": "pir",
            "binding": {
                "kind": "state_read_binding",
                "entity_id": "binary_sensor.pir",
                "source": "state",
            },
            "where": {
                "scope": "room",
                "room_id": "living",
                "zone_id": None,
                "room_ids": None,
            },
            "fact_type": "occupancy.evidence.motion.pir",
            "interpretation": {
                "kind": "mapping_interpretation",
                "mapping": {"on": True},
                "default": False,
            },
            "device_id": None,
            "related_opening_id": None,
            "unit": None,
            "unit_contract": None,
            "max_source_age": None,
            "numeric_bounds": None,
            "expected_device_class": None,
            "expected_state_class": None,
            "reliability": 1.0,
            "physical_evidence_admission": "immediate",
            "physical_evidence_vacancy": "required",
            "correlation_group": None,
            "recovery_observation": "bad",
            "display_name": None,
        },
    }
    _failure(
        lambda: decode_change_set({"base_composed_generation_id": None, "edits": [edit]}),
        "invalid_value",
        "/recovery_observation",
        identity=("layer2", "sensor", "pir"),
    )


def _casa_evidence(sensor_id="sensor-a", fact_type=None, where=None, entity_id=None):
    return _sensor(
        sensor_id,
        sensor_input=mapped(sensor_id, entity_id),
        fact_type=fact_type or f"occupancy.evidence.casa.{sensor_id}",
        where=where or Location("casa"),
        physical_evidence_admission="immediate",
        correlation_group="group",
    )


@pytest.mark.parametrize(
    ("sensor", "code", "path"),
    [
        (_sensor(fact_type="presence.evidence"), "unsupported", "/fact_type"),
        (_sensor(fact_type="occupancy.evidence"), "invalid_value", "/fact_type"),
        (
            _casa_evidence(fact_type="occupancy.evidence.person.sensor-a"),
            "unsupported",
            "/fact_type",
        ),
        (_casa_evidence(entity_id="person.alex"), "unsupported", "/entity_id"),
        (_casa_evidence(entity_id="device_tracker.phone"), "unsupported", "/entity_id"),
    ],
)
def test_physical_evidence_codes_and_paths(sensor, code, path):
    _failure(lambda: stage(sensor), code, path, identity=("layer2", "sensor", "sensor-a"))


def test_room_evidence_may_read_an_identity_tracker():
    sensor = _casa_evidence(
        fact_type="occupancy.evidence.room.sensor-a",
        where=Location("room", room_id="living"),
        entity_id="device_tracker.phone",
    )
    assert set(stage(sensor).by_id) == {"sensor-a"}


def test_core_person_sensor_with_another_namespace_is_rejected():
    from custom_components.heima.v3.runtime.person_producers import PersonProducerPlan

    plan = object.__new__(PersonProducerPlan)
    for name, value in (
        ("sensors", (_casa_evidence("core-p"),)),
        ("household_rule", None),
        ("initial_unavailable_claim", None),
        ("untracked_resident_ids", ()),
    ):
        object.__setattr__(plan, name, value)
    rooms = build_rooms()
    _failure(
        lambda: stage_sensor_candidates(
            (),
            rooms=rooms,
            zones=stage_zones((), (), rooms=rooms),
            topology=stage_topology((), rooms=rooms),
            person_plan=plan,
        ),
        "invalid_value",
        "/fact_type",
        identity=("layer2", "sensor", "core-p"),
    )


def test_person_state_interpretation_is_core_only():
    from custom_components.heima.v3.runtime.person_state_interpretation import (
        PersonStateInterpretation,
    )

    source = _broken(mapped(), interpretation=PersonStateInterpretation())
    _failure(
        lambda: stage(_sensor(sensor_input=source)),
        "unsupported",
        "/mapping",
        identity=("layer2", "sensor", "sensor-a"),
    )


def test_candidate_level_failures_have_no_edit_path():
    rooms = build_rooms()
    zones = stage_zones((), (), rooms=rooms)
    topology = stage_topology((), rooms=rooms)
    _failure(
        lambda: stage_sensor_candidates(
            (), rooms=rooms, zones=zones, topology=topology, person_plan=object()
        ),
        "invalid_type",
        None,
    )
    other = build_rooms()
    _failure(
        lambda: stage_sensor_candidates(
            (), rooms=rooms, zones=stage_zones((), (), rooms=other), topology=topology
        ),
        "conflict",
        None,
    )


def test_core_solar_pair_shape_and_fingerprint_scope():
    units = build_core_unit_conversion_registry(
        frozenset({"deg", "rad"}), (solar_angle_conversion(),)
    )
    pair = core_solar_sensor_definitions(units)
    rooms = build_rooms()
    zones = stage_zones((), (), rooms=rooms)
    topology = stage_topology((), rooms=rooms)

    def run(sensors, fingerprint, extra=()):
        return stage_sensor_candidates(
            extra,
            rooms=rooms,
            zones=zones,
            topology=topology,
            core_solar_sensors=sensors,
            solar_observer_fingerprint=fingerprint,
        )

    _failure(lambda: run(list(pair), "a" * 64), "invalid_value", None)
    _failure(lambda: run((pair[1], pair[0]), "a" * 64), "invalid_value", None)
    _failure(lambda: run(pair, "X" * 64), "invalid_value", None)
    plain = stage(_sensor()).semantic_fingerprints["sensor-a"]
    assert run(pair, "a" * 64, (_sensor(),)).semantic_fingerprints["sensor-a"] == plain


def _boolean_mapping_with_default(default):
    source = mapped()
    _broken(source.interpretation, default=default)
    return source


_CATEGORICAL = stage_mapping_interpretation({"on": "yes"}, default="no")


@pytest.mark.parametrize(
    "sensor_input",
    [
        _boolean_mapping_with_default(_CATEGORICAL.default),
        stage_sensor_input(
            StagedSensorRead("sensor-a", StateReadBinding("sensor.sensor-a")),
            _CATEGORICAL,
        ),
        numeric("sensor-a"),
    ],
)
def test_power_evidence_needs_a_boolean_mapping(sensor_input):
    _failure(
        lambda: _sensor(sensor_input=sensor_input, recovery_observation="power_evidence"),
        "invalid_value",
        "/recovery_observation",
    )


def test_numeric_bounds_shape_and_order():
    _failure(
        lambda: _sensor(sensor_input=numeric("sensor-a"), numeric_bounds=[1, 2]),
        "invalid_type",
        "/numeric_bounds",
    )
    assert _sensor(sensor_input=numeric("sensor-a"), numeric_bounds=(1, 1)).numeric_bounds == (1, 1)


def _mapping_with(values, default):
    from custom_components.heima.v3.contracts.payloads import freeze_house_fact_value

    source = mapped()
    _broken(
        source.interpretation,
        mapping={key: freeze_house_fact_value(value) for key, value in values.items()},
        default=freeze_house_fact_value(default),
    )
    return source


def test_mapping_without_a_ca4_154_domain_is_a_mapping_error():
    _failure(
        lambda: stage(_sensor(sensor_input=_mapping_with({"on": 1}, 2))),
        "invalid_value",
        "/mapping",
        identity=("layer2", "sensor", "sensor-a"),
    )


def test_unknown_interpretation_is_unsupported_without_path():
    source = _broken(mapped(), interpretation=object())
    _failure(
        lambda: stage(_sensor(sensor_input=source)),
        "unsupported",
        None,
        identity=("layer2", "sensor", "sensor-a"),
    )


def test_categorical_power_evidence_with_boolean_default_is_rejected():
    _failure(
        lambda: _sensor(
            sensor_input=_mapping_with({"on": "yes"}, False),
            recovery_observation="power_evidence",
        ),
        "invalid_value",
        "/recovery_observation",
    )


def test_source_age_gate_needs_a_state_or_attribute_binding():
    from custom_components.heima.v3.runtime.read_binding_inventory import (
        CalendarWindowReadBinding,
    )

    source = mapped()
    _broken(source.read, binding=CalendarWindowReadBinding("calendar.home"))
    _failure(
        lambda: _sensor(sensor_input=source, max_source_age=Window(60)),
        "invalid_value",
        "/max_source_age",
    )
