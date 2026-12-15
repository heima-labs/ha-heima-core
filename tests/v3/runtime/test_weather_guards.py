"""CA4-246: optional routine weather guards and fixed hazard producers."""

import asyncio
import copy
import json
from dataclasses import replace
from datetime import UTC, datetime
from sqlite3 import connect
from types import SimpleNamespace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

pytestmark = pytest.mark.usefixtures("fast_room_exit")

from custom_components.heima.v3.adapters.ha.active_cycle import HAActiveCycle
from custom_components.heima.v3.adapters.ha.sensor_reader import HASensorReader
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.bootstrap_composed_impact import (
    classify_bootstrap_impacts,
)
from custom_components.heima.v3.runtime.change_set_staging import (
    decode_change_set,
)
from custom_components.heima.v3.runtime.form_schema import SchemaReferences, form_schema
from custom_components.heima.v3.runtime.fusion_staging import (
    DirectStrategy,
    FactRef,
    FormulaStrategy,
    qualifying_hazard_fusion,
)
from custom_components.heima.v3.runtime.mapping_interpretation import stage_mapping_interpretation
from custom_components.heima.v3.runtime.object_definition_fingerprint import (
    object_definition_fingerprint,
)
from custom_components.heima.v3.runtime.reaction_authority import (
    ReactionAuthorityState,
    ReactionIdentity,
    freeze_reaction_authority,
)
from custom_components.heima.v3.runtime.reaction_guard_capabilities import (
    positive_finite_limit,
    validate_weather_binding,
    weather_passes,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
    StagedSensorRead,
)
from custom_components.heima.v3.runtime.routine_decision import (
    failed_action_guards,
    load_routine_plans,
)
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import qualifying_weather_sensor
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.storage.layer2_definition_archive import (
    read_layer2_definition_archive,
)
from custom_components.heima.v3.storage.read_composed_generation import (
    StoredLayerDefinition,
)
from tests.v3.support.active_cycle_writer import drain, run_cycle
from tests.v3.support.first_start_builders import (
    routine_change_set,
    sample_states,
    stage_first_start_change_set,
    stage_first_start_preview,
)
from tests.v3.support.no_bus_control import NoBusControlIngress
from tests.v3.support.occupancy_builders import hysteresis_edit, numeric_sensor_edit
from tests.v3.support.successor_builders import staging_failure_tuple, successor_preview

CASA = {"scope": "casa", "room_id": None, "zone_id": None, "room_ids": None}
ROOM = {"scope": "room", "room_id": "living", "zone_id": None, "room_ids": None}


def _sensor(capability="wind", *, boolean=False, where=CASA):
    unit = "km/h" if capability == "wind" else "mm"
    edit = copy.deepcopy(numeric_sensor_edit(f"{capability}_reading", where, unit=unit))
    payload = edit["payload"]
    payload["fact_type"] = f"environment.{capability}_reading"
    payload["expected_device_class"] = "wind_speed" if capability == "wind" else "precipitation"
    payload["expected_state_class"] = "measurement"
    if boolean:
        payload["fact_type"] = f"environment.{capability}_hazard"
        payload["binding"]["entity_id"] = f"binary_sensor.{capability}_hazard"
        payload["interpretation"] = {
            "kind": "mapping_interpretation",
            "mapping": {"on": True, "off": False},
            "default": {"kind": "no_default"},
        }
        payload["unit"] = None
        payload["unit_contract"] = None
        payload["expected_device_class"] = None
        payload["expected_state_class"] = None
    return edit


def _attribute_sensor(*, where=CASA, domain="weather"):
    edit = _sensor(where=where)
    payload = edit["payload"]
    payload["binding"] = {
        "kind": "attribute_read_binding",
        "entity_id": f"{domain}.home",
        "attribute": "wind_speed",
        "source": "attribute",
    }
    payload["expected_device_class"] = None
    payload["expected_state_class"] = None
    payload["unit_contract"]["source_unit_authority"] = "declared_attribute_contract"
    return edit


def _change_set(capability="wind", *, kind="reading", binding=None, sensor=None):
    change_set = routine_change_set(power=True)
    sensor = sensor if sensor is not None else _sensor(capability, boolean=kind == "hazard_state")
    change_set["edits"].append(sensor)
    profile = next(edit for edit in change_set["edits"] if edit["object_kind"] == "guard_profile")
    canonical = (
        {
            "kind": "reading",
            "fact_type": f"environment.{capability}_reading",
            "where": CASA,
            "unit": "km/h" if capability == "wind" else "mm",
            "limit": 40,
        }
        if kind == "reading"
        else {
            "kind": "hazard_state",
            "fact_type": f"environment.{capability}_hazard",
            "where": CASA,
        }
    )
    profile["payload"]["bindings"].append(
        {
            "capability": {"capability_id": capability, "version": "1"},
            "canonical_binding": binding if binding is not None else canonical,
        }
    )
    change_set["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    return change_set


def _hazard_fusion(*, direction="above", where=CASA, source_state_class="measurement"):
    change_set = _change_set(
        "wind", kind="hazard_state", sensor=_sensor("wind", boolean=False, where=where)
    )
    sensor = next(
        edit
        for edit in change_set["edits"]
        if edit["object_kind"] == "sensor" and edit["object_id"] == "wind_reading"
    )
    sensor["payload"]["expected_state_class"] = source_state_class
    rule = copy.deepcopy(
        hysteresis_edit("wind_hazard", "wind_reading", where, direction=direction, unit="km/h")
    )
    payload = rule["payload"]
    payload["inputs"][0]["fact_type"] = "environment.wind_reading"
    payload["inputs"][1]["fact_type"] = "environment.wind_hazard"
    payload["produces"] = "environment.wind_hazard"
    payload["strategy"]["configuration"]["entry_threshold"] = 20 if direction == "below" else 40
    payload["strategy"]["configuration"]["exit_threshold"] = 40 if direction == "below" else 25
    change_set["edits"].append(rule)
    change_set["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    return change_set


def _states(capability="wind", *, boolean=False):
    prior = sample_states()
    unit = "km/h" if capability == "wind" else "mm"
    entity_id = f"binary_sensor.{capability}_hazard" if boolean else f"sensor.{capability}_reading"
    state = SimpleNamespace(
        state="off" if boolean else "39",
        attributes={} if boolean else {"unit_of_measurement": unit},
        last_reported=datetime.now(UTC),
    )
    return SimpleNamespace(get=lambda entity: state if entity == entity_id else prior.get(entity))


def _stage(change_set, capability="wind", *, boolean=False, states=None):
    decoded = decode_change_set(change_set)
    registry = stage_first_start_change_set(
        change_set,
        area_names={},
        states=_states(capability, boolean=boolean) if states is None else states,
    )
    return stage_first_start_preview(registry, layer5_edits=decoded.layer5_edits)


def _attribute_states(*, present=True):
    prior = sample_states()
    weather = SimpleNamespace(
        state="sunny",
        attributes={"wind_speed_unit": "km/h", **({"wind_speed": 39} if present else {})},
        last_reported=datetime.now(UTC),
    )
    return SimpleNamespace(
        get=lambda entity: weather if entity == "weather.home" else prior.get(entity)
    )


def _failure(change_set, capability="wind", *, boolean=False):
    return staging_failure_tuple(
        lambda _value: _stage(change_set, capability, boolean=boolean), None
    )


def _successor(base, edit, states):
    return successor_preview(base, edit, states)


@pytest.mark.spec("CA4-246/S1")
@pytest.mark.parametrize(("value", "failed"), [(39, ()), (40, ("wind",)), (41, ("wind",))])
def test_wind_reading_limit(value, failed):
    plan = load_routine_plans(_stage(_change_set()).records[3])[0]
    fact = SimpleNamespace(value=value, how=SimpleNamespace(available=True))
    assert (
        failed_action_guards(
            plan,
            SimpleNamespace(
                current_layer2_facts={
                    state_identity_key("environment.wind_reading", Location("casa")): fact
                },
                semantic_claims={},
            ),
        )
        == failed
    )


@pytest.mark.spec("CA4-246/S4")
@pytest.mark.parametrize(
    ("value", "expected"),
    [("1", False), (True, False), (10**1000, False), (0, False), (1, True), (float("inf"), False)],
)
def test_positive_finite_limit_boundaries(value, expected):
    assert positive_finite_limit(value) is expected


@pytest.mark.spec("CA4-246/S2")
@pytest.mark.parametrize("value", [True, float("nan")])
def test_non_numeric_or_nonfinite_fact_vetoes(value):
    fact = SimpleNamespace(value=value, how=SimpleNamespace(available=True))
    assert weather_passes(fact, 40) is False


@pytest.mark.spec("CA4-246/S5")
@pytest.mark.spec("CA4-248/S3")
@pytest.mark.parametrize(
    ("change", "expected"),
    [("baseline", True), ("room", False), ("slot", False), ("state_class", False)],
)
def test_weather_sensor_qualification_requires_casa_slot_measurement(change, expected):
    registry = stage_first_start_change_set(_change_set(), area_names={}, states=_states())
    sensor = registry.sensors.by_id["wind_reading"]
    changed = (
        replace(sensor, where=Location("room", room_id="living"))
        if change == "room"
        else replace(sensor, expected_device_class="precipitation")
        if change == "slot"
        else replace(sensor, expected_state_class="total_increasing")
        if change == "state_class"
        else sensor
    )
    assert qualifying_weather_sensor(changed, "wind") is expected


@pytest.mark.spec("CA4-248/S3")
@pytest.mark.spec("CA4-209/S7")
def test_weather_wind_attribute_stages_as_reading_and_hazard_input():
    reading = _change_set(sensor=_attribute_sensor())
    registry = _stage(reading, states=_attribute_states())
    sensor = registry.registry.sensors.by_id["wind_reading"]
    assert qualifying_weather_sensor(sensor, "wind") is True
    assert qualifying_weather_sensor(sensor, "precipitation") is False
    bindings = next(
        field
        for field in form_schema(
            "guard_profile", SchemaReferences(sensor_producers=(sensor,))
        ).fields
        if field.field_path == "/bindings"
    )
    wind = next(
        variant for variant in bindings.item_fields[0].variants if variant.variant == "wind"
    )
    reading = next(
        variant for variant in wind.item_fields[0].variants if variant.variant == "reading"
    )
    assert reading.item_fields[0].choices == ("environment.wind_reading",)

    hazard = _hazard_fusion()
    next(edit for edit in hazard["edits"] if edit["object_id"] == "wind_reading")["payload"] = (
        _attribute_sensor()["payload"]
    )
    staged = _stage(hazard, states=_attribute_states())
    rule = staged.registry.fusions.by_id["wind_hazard"]
    assert qualifying_hazard_fusion(rule, staged.registry.sensors) is True


@pytest.mark.spec("CA4-248/S3")
def test_weather_wind_attribute_requires_numeric_interpretation():
    staged = _stage(_change_set(sensor=_attribute_sensor()), states=_attribute_states())
    sensor = staged.registry.sensors.by_id["wind_reading"]
    mapped_input = stage_sensor_input(
        sensor.sensor_input.read,
        stage_mapping_interpretation({"39": True}),
    )
    assert qualifying_weather_sensor(replace(sensor, sensor_input=mapped_input), "wind") is False


@pytest.mark.spec("CA4-248/S3")
@settings(max_examples=25)
@given(st.text(alphabet="abc012_", min_size=1, max_size=12))
def test_weather_wind_row_depends_on_domain_not_entity_name(object_id):
    staged = _stage(_change_set(sensor=_attribute_sensor()), states=_attribute_states())
    sensor = staged.registry.sensors.by_id["wind_reading"]
    for domain, expected in (("weather", True), ("climate", False)):
        read = StagedSensorRead(
            "wind_reading", AttributeReadBinding(f"{domain}.{object_id}", "wind_speed")
        )
        source = stage_sensor_input(
            read,
            sensor.sensor_input.interpretation,
            unit_contract=sensor.sensor_input.unit_contract,
            expected_unit="km/h",
        )
        assert qualifying_weather_sensor(replace(sensor, sensor_input=source), "wind") is expected


@pytest.mark.spec("CA4-248/S3")
@pytest.mark.parametrize("change", ["room", "domain"])
def test_weather_wind_attribute_qualification_rejects_wrong_scope_or_row(change):
    edit = _attribute_sensor(
        where=ROOM if change == "room" else CASA,
        domain="climate" if change == "domain" else "weather",
    )
    states = _attribute_states()
    if change == "domain":
        weather = states.get("weather.home")
        prior = sample_states()
        states = SimpleNamespace(
            get=lambda entity: weather if entity == "climate.home" else prior.get(entity)
        )
    change_set = _change_set("wind", sensor=edit)
    with pytest.raises(StagingFailure) as failure:
        _stage(change_set, states=states)
    assert failure.value.code == ("unknown_reference" if change == "room" else "invalid_value")


@pytest.mark.spec("CA4-209/S9")
def test_weather_wind_attribute_qualification_rejects_precipitation_row():
    edit = _attribute_sensor(where=CASA, domain="weather")
    edit["payload"]["fact_type"] = "environment.precipitation_reading"
    with pytest.raises(StagingFailure) as failure:
        _stage(_change_set("precipitation", sensor=edit), states=_attribute_states())
    assert failure.value.code == "invalid_value"


@pytest.mark.spec("CA4-248/S8")
def test_missing_weather_wind_attribute_is_unavailable_and_vetoes_reading():
    change_set = _change_set(sensor=_attribute_sensor())
    staged = _stage(change_set, states=_attribute_states())
    sensor = staged.registry.sensors.by_id["wind_reading"]
    assessed = HASensorReader(_attribute_states(present=False)).assess(
        sensor, format_instant(datetime.now(UTC))
    )
    assert assessed.available is False
    plan = load_routine_plans(staged.records[3])[0]
    fact = SimpleNamespace(value=assessed.value, how=SimpleNamespace(available=assessed.available))
    assert failed_action_guards(
        plan,
        SimpleNamespace(
            current_layer2_facts={
                state_identity_key("environment.wind_reading", Location("casa")): fact
            },
            semantic_claims={},
        ),
    ) == ("wind",)


@pytest.mark.spec("CA4-246/S9")
@pytest.mark.parametrize("change", ["strategy", "formula", "non_sensor_input"])
def test_hazard_fusion_qualification_rejects_other_producers(change):
    registry = stage_first_start_change_set(_hazard_fusion(), area_names={}, states=_states())
    rule = registry.fusions.by_id["wind_hazard"]
    if change == "strategy":
        changed = replace(rule, strategy=DirectStrategy())
    elif change == "formula":
        changed = replace(rule, strategy=FormulaStrategy("numeric.difference.v1", {}))
    else:
        changed = replace(
            rule, inputs=(FactRef("environment.other_numeric", Location("casa")), *rule.inputs[1:])
        )
    assert qualifying_hazard_fusion(rule, registry.sensors) is True
    assert qualifying_hazard_fusion(changed, registry.sensors) is False


@pytest.mark.spec("CA4-246/S2")
@pytest.mark.parametrize(
    "fact",
    [
        None,
        SimpleNamespace(value=30, how=SimpleNamespace(available=False)),
        SimpleNamespace(value="30", how=SimpleNamespace(available=True)),
    ],
)
def test_unavailable_stale_or_nonnumeric_reading_vetoes(fact):
    plan = load_routine_plans(_stage(_change_set()).records[3])[0]
    assert failed_action_guards(
        plan,
        SimpleNamespace(
            current_layer2_facts={
                state_identity_key("environment.wind_reading", Location("casa")): fact
            },
            semantic_claims={},
        ),
    ) == ("wind",)


@pytest.mark.spec("CA4-246/S3")
@pytest.mark.spec("CA4-246/S5")
@pytest.mark.parametrize("change", ["total_increasing", "room"])
def test_nonmeasurement_or_room_reading_rejects(change):
    sensor = _sensor("precipitation", where=ROOM if change == "room" else CASA)
    if change == "total_increasing":
        sensor["payload"]["expected_state_class"] = "total_increasing"
    binding = (
        {
            "kind": "reading",
            "fact_type": "environment.precipitation_reading",
            "where": ROOM,
            "unit": "mm",
            "limit": 40,
        }
        if change == "room"
        else None
    )
    result = _failure(_change_set("precipitation", sensor=sensor, binding=binding), "precipitation")
    assert result == (
        "invalid_value",
        "/bindings/1/canonical_binding/fact_type"
        if change == "total_increasing"
        else "/bindings/1/canonical_binding/where",
        {},
        "layer5",
        "guard_profile",
        "living_occupancy",
    )


@pytest.mark.spec("CA4-246/S4")
@pytest.mark.parametrize(
    ("change", "path"), [("zero", "/limit"), ("missing", "/limit"), ("unit", "/unit")]
)
def test_invalid_reading_decision_rejects(change, path):
    binding = {
        "kind": "reading",
        "fact_type": "environment.wind_reading",
        "where": CASA,
        "unit": "km/h",
        "limit": 40,
    }
    if change == "zero":
        binding["limit"] = 0
    if change == "missing":
        del binding["limit"]
    if change == "unit":
        binding["unit"] = "m/s"
    result = _failure(_change_set(binding=binding))
    assert result == (
        "invalid_value" if change != "missing" else "required",
        "/bindings/1/canonical_binding" + path,
        {},
        "layer5",
        "guard_profile",
        "living_occupancy",
    )


@pytest.mark.spec("CA4-246/S6")
def test_canonical_unit_change_breaks_bound_reading():
    change_set = _change_set()
    base = _stage(change_set)
    sensor = base.registry.sensors.by_id["wind_reading"]
    payload = copy.deepcopy(
        next(item["payload"] for item in change_set["edits"] if item["object_id"] == "wind_reading")
    )
    payload["unit"] = "m/s"
    payload["unit_contract"]["source_unit"] = "m/s"
    payload["unit_contract"]["canonical_unit"] = "m/s"
    edit = {
        "owner_layer": "layer2",
        "object_kind": "sensor",
        "object_id": "wind_reading",
        "operation": "replace",
        "expected_fingerprint": object_definition_fingerprint("sensor", sensor),
        "payload": payload,
    }
    old = sample_states()
    changed = SimpleNamespace(
        state="12",
        attributes={"unit_of_measurement": "m/s"},
        last_reported=datetime.now(UTC),
    )
    states = SimpleNamespace(
        get=lambda entity: changed if entity == "sensor.wind_reading" else old.get(entity)
    )
    preview = _successor(base, edit, states)
    assert ("guard_profile:living_occupancy", "breaking", "wind guard") in {
        (entry.consumer_id, entry.classification, entry.cause)
        for entry in preview.impact.entries
        if entry.layer == "layer5"
    }


@pytest.mark.spec("CA4-246/S6")
def test_bootstrap_classifies_stored_wind_guard_against_candidate_sensor():
    change_set = _change_set()
    base = _stage(change_set)
    archive = read_layer2_definition_archive(
        StoredLayerDefinition(base.records[0].ref, base.records[0].definition_bytes)
    )

    def impacts(candidate):
        return classify_bootstrap_impacts(
            archive,
            base.records[2],
            base.records[3],
            candidate.registry,
            candidate.semantic,
            current_invalidated=frozenset(),
        )

    def wind_guard_entries(entries):
        return {
            (entry.classification, entry.cause)
            for entry in entries
            if entry.layer == "layer5" and entry.consumer_id == "guard_profile:living_occupancy"
        }

    assert wind_guard_entries(impacts(base)) == set()

    sensor = base.registry.sensors.by_id["wind_reading"]
    payload = copy.deepcopy(
        next(item["payload"] for item in change_set["edits"] if item["object_id"] == "wind_reading")
    )
    payload["unit"] = "m/s"
    payload["unit_contract"]["source_unit"] = "m/s"
    payload["unit_contract"]["canonical_unit"] = "m/s"
    unit_edit = {
        "owner_layer": "layer2",
        "object_kind": "sensor",
        "object_id": "wind_reading",
        "operation": "replace",
        "expected_fingerprint": object_definition_fingerprint("sensor", sensor),
        "payload": payload,
    }
    old = sample_states()
    changed = SimpleNamespace(
        state="12",
        attributes={"unit_of_measurement": "m/s"},
        last_reported=datetime.now(UTC),
    )
    changed_unit = _successor(
        base,
        unit_edit,
        SimpleNamespace(
            get=lambda entity: changed if entity == "sensor.wind_reading" else old.get(entity)
        ),
    )
    assert wind_guard_entries(impacts(changed_unit)) == {("breaking", "wind guard")}

    replacement = copy.deepcopy(
        next(item["payload"] for item in change_set["edits"] if item["object_id"] == "wind_reading")
    )
    replacement["binding"]["entity_id"] = "sensor.wind_reading_alt"
    entity_edit = {
        **unit_edit,
        "payload": replacement,
    }
    alternate = SimpleNamespace(
        state="39",
        attributes={"unit_of_measurement": "km/h"},
        last_reported=datetime.now(UTC),
    )
    changed_execution = _successor(
        base,
        entity_edit,
        SimpleNamespace(
            get=lambda entity: alternate if entity == "sensor.wind_reading_alt" else old.get(entity)
        ),
    )
    assert wind_guard_entries(impacts(changed_execution)) == {("semantic_only", "wind guard")}


@pytest.mark.spec("CA4-246/S4")
def test_nonfinite_limit_rejects_at_binding_validation():
    change_set = _change_set()
    registry = stage_first_start_change_set(change_set, area_names={}, states=_states())
    binding = {
        "capability_id": "wind",
        "version": "1",
        "kind": "reading",
        "fact_type": "environment.wind_reading",
        "where": {"scope": "casa", "room_id": None},
        "unit": "km/h",
        "limit": float("inf"),
    }
    with pytest.raises(StagingFailure) as caught:
        validate_weather_binding(binding, "/bindings/1", "wind", registry)
    assert (caught.value.code, caught.value.field_path, caught.value.params) == (
        "invalid_value",
        "/bindings/1/limit",
        {},
    )


@pytest.mark.spec("CA4-246/S7")
@pytest.mark.parametrize(
    ("value", "available", "failed"),
    [
        (True, True, ("precipitation",)),
        (False, True, ()),
        (False, False, ("precipitation",)),
    ],
)
def test_boolean_hazard(value, available, failed):
    plan = load_routine_plans(
        _stage(
            _change_set("precipitation", kind="hazard_state"),
            "precipitation",
            boolean=True,
        ).records[3]
    )[0]
    fact = SimpleNamespace(value=value, how=SimpleNamespace(available=available))
    assert (
        failed_action_guards(
            plan,
            SimpleNamespace(
                current_layer2_facts={
                    state_identity_key("environment.precipitation_hazard", Location("casa")): fact
                }
            ),
        )
        == failed
    )


@pytest.mark.spec("CA4-246/S8")
def test_above_hysteresis_hazard_remains_a_veto_below_entry_threshold():
    plan = load_routine_plans(_stage(_hazard_fusion()).records[3])[0]
    guard = plan.action_guards[0]
    hazard_key = state_identity_key("environment.wind_hazard", Location("casa"))
    assert guard.inputs[0].key == hazard_key
    # The Fusion output remains true at 30 km/h until its 25 km/h exit threshold.
    fact = SimpleNamespace(value=True, how=SimpleNamespace(available=True))
    assert failed_action_guards(
        plan, SimpleNamespace(current_layer2_facts={hazard_key: fact}, semantic_claims={})
    ) == ("wind",)


@pytest.mark.spec("CA4-246/S9")
@pytest.mark.parametrize("change", ["below", "room", "total_increasing"])
def test_invalid_hazard_fusion_rejects_registration(change):
    change_set = _hazard_fusion(
        direction="below" if change == "below" else "above",
        where=ROOM if change == "room" else CASA,
        source_state_class="total_increasing" if change == "total_increasing" else "measurement",
    )
    result = _failure(change_set)
    assert result == (
        "invalid_value",
        "/strategy" if change != "room" else "/where",
        {},
        "layer2",
        "fusion_rule",
        "wind_hazard",
    )


@pytest.mark.spec("CA4-246/S9")
@pytest.mark.parametrize("change", ["numeric", "room", "other_fact"])
def test_invalid_hazard_sensor_or_binding_rejects(change):
    sensor = _sensor("wind", boolean=change != "numeric", where=ROOM if change == "room" else CASA)
    if change == "numeric":
        sensor["payload"]["fact_type"] = "environment.wind_hazard"
    binding = (
        {"kind": "hazard_state", "fact_type": "environment.other_hazard", "where": CASA}
        if change == "other_fact"
        else None
    )
    result = _failure(
        _change_set("wind", kind="hazard_state", sensor=sensor, binding=binding),
        boolean=change != "numeric",
    )
    expected = (
        "invalid_value",
        "/mapping"
        if change == "numeric"
        else "/where"
        if change == "room"
        else "/bindings/1/canonical_binding/fact_type",
        {},
        "layer5" if change == "other_fact" else "layer2",
        "guard_profile" if change == "other_fact" else "sensor",
        "living_occupancy" if change == "other_fact" else "wind_reading",
    )
    assert result == expected


@pytest.mark.spec("CA4-246/S9")
def test_competing_hazard_producer_rejects_registration():
    change_set = _hazard_fusion()
    competitor = _sensor("wind", boolean=True)
    competitor["object_id"] = "wind_hazard_sensor"
    competitor["payload"]["sensor_id"] = "wind_hazard_sensor"
    change_set["edits"].append(competitor)
    change_set["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    result = _failure(change_set)
    assert result == ("duplicate", "/where", {}, "layer2", "fusion_rule", "wind_hazard")


@pytest.mark.spec("CA4-202/S1")
@pytest.mark.asyncio
async def test_weather_input_change_releases_open_guard_veto_once(tmp_path):
    runtime = await start_ha_runtime(tmp_path / "weather.sqlite3")
    base = sample_states()
    reading = SimpleNamespace(
        state="40",
        attributes={"unit_of_measurement": "km/h"},
        last_reported=datetime.now(UTC),
    )
    states = SimpleNamespace(
        get=lambda entity: reading if entity == "sensor.wind_reading" else base.get(entity)
    )
    for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
        states.get(entity_id).last_reported = datetime.now(UTC)
    change_set = _change_set()
    registry = stage_first_start_change_set(change_set, area_names={}, states=states)
    preview = stage_first_start_preview(
        registry, layer5_edits=decode_change_set(change_set).layer5_edits
    )
    await runtime.commit_first_start(
        preview,
        actor_ref="admin",
        operation_id="weather-install",
        change_set_fingerprint="weather-edit",
        reviewed_fingerprint=preview.impact.fingerprint,
    )
    authority = await runtime.frozen_reaction_authority()
    approved = freeze_reaction_authority(
        tuple(
            (
                ReactionIdentity(reaction_id, generation_id, True),
                ReactionAuthorityState("authorized", True, True, "resident"),
            )
            for reaction_id, generation_id, _ in authority.active_modes
        ),
        authority.layer5_generation_fingerprint,
    )

    async def approved_authority():
        return approved

    runtime.frozen_reaction_authority = approved_authority
    calls = []

    class Services:
        async def async_call(
            self, domain, service, data, *, blocking, return_response, context=None
        ):
            calls.append((domain, service, data))
            states.get("light.lamp").state = "on" if service == "turn_on" else "off"

    owner = HAActiveCycle(
        SimpleNamespace(
            states=states,
            services=Services(),
            loop=asyncio.get_running_loop(),
            is_running=True,
        ),
        runtime,
        runtime.active_composition,
        control=NoBusControlIngress(),
    )

    async def cycle():
        await run_cycle(owner)
        await asyncio.sleep(0.12)
        if owner._task is not None:
            await drain(owner)

    def decisions():
        with connect(tmp_path / "weather.sqlite3") as connection:
            return [
                json.loads(blob)["fact"]["value"]
                for (blob,) in connection.execute("SELECT fact_bytes FROM cycle_facts_v1")
                if json.loads(blob)["fact"]["fact_type"].startswith("reaction.decision.")
            ]

    try:
        await cycle()
        for entity_id in ("binary_sensor.motion", "binary_sensor.casa_motion"):
            states.get(entity_id).state = "on"
            states.get(entity_id).last_reported = datetime.now(UTC)
        await cycle()
        blocked = [item for item in decisions() if item["admission"] == "blocked"]
        assert blocked and blocked[-1]["admission_suppression_codes"] == ["action_guard_active"]
        activation_id = blocked[-1]["reaction_activation_id"]
        assert activation_id and calls == []
        reading.state = "39"
        reading.last_reported = datetime.now(UTC)
        await cycle()
        admitted = [item for item in decisions() if item["admission"] == "admitted"]
        assert len(admitted) == 1
        assert admitted[0]["reaction_activation_id"] == activation_id
        assert calls == [("light", "turn_on", {"entity_id": "light.lamp"})]
    finally:
        await owner.aclose()
        await runtime.aclose()


@pytest.mark.spec("CA4-247/S18")
def test_privacy_binding_is_not_a_guard_capability():
    change_set = _change_set()
    profile = next(edit for edit in change_set["edits"] if edit["object_kind"] == "guard_profile")
    profile["payload"]["bindings"] = [
        {
            "capability": {"capability_id": "privacy", "version": "1"},
            "canonical_binding": {"fact_type": "privacy.active", "where": CASA},
        }
    ]
    assert _failure(change_set) == (
        "invalid_value",
        "/bindings/0/capability/capability_id",
        {},
        "layer5",
        "guard_profile",
        "living_occupancy",
    )
