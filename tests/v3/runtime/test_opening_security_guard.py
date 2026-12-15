"""CA4-246 opening security and Layer 2 §2.10 alarm Sensor contracts."""

import copy
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from custom_components.heima.v3.adapters.ha import change_set_snapshot
from custom_components.heima.v3.adapters.ha.reaction_resources import reaction_descriptor_labels
from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.bootstrap_composed_impact import (
    _opening_security_bootstrap_impact,
    classify_bootstrap_impacts,
)
from custom_components.heima.v3.runtime.change_set_preview import stage_change_set_preview
from custom_components.heima.v3.runtime.change_set_staging import (
    decode_change_set,
    stage_change_set,
)
from custom_components.heima.v3.runtime.fact_consumer_impact import ProducerValueSignature
from custom_components.heima.v3.runtime.mapping_interpretation import (
    NO_DEFAULT,
    stage_mapping_interpretation,
)
from custom_components.heima.v3.runtime.object_definition_fingerprint import (
    object_definition_fingerprint,
)
from custom_components.heima.v3.runtime.reaction_consumer_impact import _opening_security_impact
from custom_components.heima.v3.runtime.reaction_guard_capabilities import opening_security_passes
from custom_components.heima.v3.runtime.routine_decision import (
    failed_action_guards,
    load_routine_plans,
)
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.successor_change_set import decode_successor_change_set
from custom_components.heima.v3.storage.layer2_definition_archive import (
    read_layer2_definition_archive,
)
from custom_components.heima.v3.storage.read_composed_generation import StoredLayerDefinition
from tests.v3.support.first_start_builders import (
    routine_change_set,
    sample_states,
    stage_first_start_change_set,
    stage_first_start_preview,
)
from tests.v3.support.occupancy_builders import hysteresis_edit, numeric_sensor_edit

CASA = {"scope": "casa", "room_id": None, "zone_id": None, "room_ids": None}
ALARM = (
    "disarmed",
    "armed_home",
    "armed_away",
    "armed_night",
    "armed_vacation",
    "arming",
    "pending",
    "triggered",
)


def impact_registry(*, alarm=True):
    sensors = (SimpleNamespace(fact_type="security.alarm_mode"),) if alarm else ()
    return SimpleNamespace(sensors=SimpleNamespace(sensors=sensors))


def impact_binding(*, alarm=True):
    return {
        "capability_id": "opening_security",
        "version": "1",
        "occupancy": {"fact_type": "occupancy", "where": {"scope": "casa", "room_id": None}},
        "alarm_mode": {
            "fact_type": "security.alarm_mode",
            "where": {"scope": "casa", "room_id": None},
        }
        if alarm
        else None,
    }


@pytest.mark.spec("CA4-246/S12")
@pytest.mark.parametrize(
    ("alarm_bound", "old_fingerprint", "new_fingerprint", "semantic", "expected"),
    [
        (False, None, None, None, None),
        (False, None, None, "semantic_only", "semantic_only"),
        (True, "same", "same", None, None),
        (True, "old", "new", None, "semantic_only"),
        (True, "old", None, None, "breaking"),
        (True, "old", "new", "breaking", "breaking"),
    ],
)
def test_bootstrap_opening_security_impact_decision(
    alarm_bound,
    old_fingerprint,
    new_fingerprint,
    semantic,
    expected,
):
    key = ("security.alarm_mode", Location("casa"))
    old = {key: old_fingerprint} if old_fingerprint is not None else {}
    new = (
        {
            key: ProducerValueSignature(
                FactValueContract("categorical", tuple(sorted(ALARM))), new_fingerprint
            )
        }
        if new_fingerprint is not None
        else {}
    )
    result = _opening_security_bootstrap_impact(
        impact_binding(alarm=alarm_bound),
        impact_registry(alarm=alarm_bound),
        old,
        new,
        lambda source: semantic if source == ("occupancy", Location("casa")) else "breaking",
    )
    assert result == expected


@pytest.mark.spec("CA4-246/S12")
def test_bootstrap_rejects_non_alarm_contract():
    key = ("security.alarm_mode", Location("casa"))
    result = _opening_security_bootstrap_impact(
        impact_binding(),
        impact_registry(),
        {key: "same"},
        {key: ProducerValueSignature(FactValueContract("boolean"), "same")},
        lambda source: None,
    )
    assert result == "breaking"


@pytest.mark.spec("CA4-246/S12")
@pytest.mark.parametrize(
    ("new_occupancy", "impacted", "expected"),
    [
        (None, frozenset(), "breaking"),
        ("changed", frozenset(), "semantic_only"),
        ("same", frozenset({"casa_occupancy"}), "semantic_only"),
        ("same", frozenset(), None),
    ],
)
def test_successor_opening_security_occupancy_impact(new_occupancy, impacted, expected):
    key = ("occupancy", Location("casa"))
    contract = FactValueContract("categorical", ("absent", "present"))
    old = {key: ProducerValueSignature(contract, "same")}
    new = {key: ProducerValueSignature(contract, new_occupancy)} if new_occupancy else {}
    result = _opening_security_impact(
        impact_binding(alarm=False),
        impact_registry(alarm=False),
        impact_registry(alarm=False),
        old,
        new,
        {key: "casa_occupancy"},
        impacted,
    )
    assert result == expected


@pytest.mark.spec("CA4-246/S12")
@pytest.mark.parametrize(
    ("old_present", "contract_changed"),
    [
        (False, False),
        (True, True),
    ],
)
def test_successor_rejects_missing_or_changed_occupancy(old_present, contract_changed):
    key = ("occupancy", Location("casa"))
    old_contract = FactValueContract("categorical", ("absent", "present"))
    new_contract = (
        FactValueContract("categorical", ("away", "present")) if contract_changed else old_contract
    )
    old = {key: ProducerValueSignature(old_contract, "same")} if old_present else {}
    new = {key: ProducerValueSignature(new_contract, "same")}
    assert (
        _opening_security_impact(
            impact_binding(alarm=False),
            impact_registry(alarm=False),
            impact_registry(alarm=False),
            old,
            new,
            {key: "casa_occupancy"},
            frozenset(),
        )
        == "breaking"
    )


@pytest.mark.spec("CA4-246/S12")
@pytest.mark.parametrize(
    ("old_alarm", "new_alarm", "impacted", "expected"),
    [
        ("same", "same", False, None),
        ("old", "new", False, "semantic_only"),
        ("same", "same", True, "semantic_only"),
        (None, "same", False, "breaking"),
        ("same", None, False, "breaking"),
    ],
)
def test_successor_opening_security_alarm_impact(old_alarm, new_alarm, impacted, expected):
    occupancy_key = ("occupancy", Location("casa"))
    alarm_key = ("security.alarm_mode", Location("casa"))
    occupancy = ProducerValueSignature(
        FactValueContract("categorical", ("absent", "present")), "same"
    )
    contract = FactValueContract("categorical", tuple(sorted(ALARM)))
    old_signatures = {alarm_key: ProducerValueSignature(contract, old_alarm)} if old_alarm else {}
    new_signatures = {alarm_key: ProducerValueSignature(contract, new_alarm)} if new_alarm else {}
    active_registry = impact_registry()
    candidate_registry = impact_registry()
    with (
        patch(
            "custom_components.heima.v3.runtime.reaction_consumer_impact.registry_producer_signatures",
            side_effect=[old_signatures, new_signatures],
        ),
        patch(
            "custom_components.heima.v3.runtime.reaction_consumer_impact.impacted_layer2_fact_sources",
            return_value={alarm_key} if impacted else set(),
        ) as changed_sources,
    ):
        result = _opening_security_impact(
            impact_binding(),
            active_registry,
            candidate_registry,
            {occupancy_key: occupancy},
            {occupancy_key: occupancy},
            {occupancy_key: "casa_occupancy"},
            frozenset(),
        )
    if old_alarm and new_alarm and old_alarm == new_alarm:
        changed_sources.assert_called_once_with(active_registry, candidate_registry)
    assert result == expected


@pytest.mark.spec("CA4-246/S12")
def test_successor_rejects_alarm_contract_change():
    occupancy_key = ("occupancy", Location("casa"))
    alarm_key = ("security.alarm_mode", Location("casa"))
    occupancy = ProducerValueSignature(
        FactValueContract("categorical", ("absent", "present")), "same"
    )
    old = {
        alarm_key: ProducerValueSignature(
            FactValueContract("categorical", tuple(sorted(ALARM))), "same"
        )
    }
    new = {
        alarm_key: ProducerValueSignature(FactValueContract("categorical", ("disarmed",)), "same")
    }
    with patch(
        "custom_components.heima.v3.runtime.reaction_consumer_impact.registry_producer_signatures",
        side_effect=[old, new],
    ):
        assert (
            _opening_security_impact(
                impact_binding(),
                impact_registry(),
                impact_registry(),
                {occupancy_key: occupancy},
                {occupancy_key: occupancy},
                {occupancy_key: "casa_occupancy"},
                frozenset(),
            )
            == "breaking"
        )


def alarm_edit():
    edit = numeric_sensor_edit("alarm_mode", CASA)
    payload = edit["payload"]
    payload["fact_type"] = "security.alarm_mode"
    payload["unit"] = None
    payload["unit_contract"] = None
    payload["interpretation"] = {
        "kind": "mapping_interpretation",
        "mapping": {value: value for value in ALARM},
        "default": {"kind": "no_default"},
    }
    payload["binding"]["entity_id"] = "alarm_control_panel.house"
    return edit


def change_set(*, alarm=False, canonical=None):
    value = routine_change_set(power=True)
    profile = next(edit for edit in value["edits"] if edit["object_kind"] == "guard_profile")
    profile["payload"]["bindings"].append(
        {
            "capability": {"capability_id": "opening_security", "version": "1"},
            "canonical_binding": canonical
            if canonical is not None
            else {
                "occupancy": {"fact_type": "occupancy", "where": CASA},
                "alarm_mode": {"fact_type": "security.alarm_mode", "where": CASA}
                if alarm
                else None,
            },
        }
    )
    if alarm:
        value["edits"].append(alarm_edit())
    value["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    return value


def stage(value):
    decoded = decode_change_set(value)
    states = sample_states()
    alarm = SimpleNamespace(state="disarmed", attributes={}, last_reported=None)
    source = SimpleNamespace(
        state="30", attributes={"unit_of_measurement": "lx"}, last_reported=None
    )
    wrapped = SimpleNamespace(
        get=lambda entity: (
            alarm
            if entity == "alarm_control_panel.house"
            else source
            if entity == "sensor.alarm_source"
            else states.get(entity)
        )
    )
    registry = stage_first_start_change_set(value, area_names={}, states=wrapped)
    return stage_first_start_preview(registry, layer5_edits=decoded.layer5_edits)


def failure(value):
    with pytest.raises(StagingFailure) as caught:
        stage(value)
    error = caught.value
    return (
        error.code,
        error.field_path,
        error.params,
        error.owner_layer,
        error.object_kind,
        error.object_id,
    )


def successor(base, edit, states):
    request = {
        "base_composed_generation_id": base.producers.manifest.composed_generation_id,
        "edits": [edit],
    }
    decoded = decode_successor_change_set(request, base)
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    with patch.object(change_set_snapshot, "import_module", return_value=area_registry):
        snapshot = change_set_snapshot.snapshot_registry_ha(
            SimpleNamespace(states=states),
            sensors=decoded.definitions.sensors,
            actuators=decoded.definitions.actuators,
        )
    return stage_change_set_preview(
        stage_change_set(decoded, snapshot),
        labels=reaction_descriptor_labels(),
        active=base,
        stored_layer5=base.records[3],
        layer5_edits=decoded.layer5_edits,
        base_composed_generation_id=request["base_composed_generation_id"],
    )


def alarm_states():
    base = sample_states()
    alarm = SimpleNamespace(state="disarmed", attributes={}, last_reported=datetime.now(UTC))
    return SimpleNamespace(
        get=lambda entity: alarm if entity == "alarm_control_panel.house" else base.get(entity)
    )


@pytest.mark.spec("CA4-246/S11")
@pytest.mark.parametrize(
    ("value", "available", "expected"),
    [
        ("present", True, ()),
        ("absent", True, ("opening_security",)),
        ("present", False, ("opening_security",)),
    ],
)
def test_no_alarm_occupancy_admission(value, available, expected):
    plan = load_routine_plans(stage(change_set()).records[3])[0]
    guard = next(item for item in plan.action_guards if item.capability_id == "opening_security")
    occupancy = SimpleNamespace(value=value, how=SimpleNamespace(available=available))
    snapshot = SimpleNamespace(semantic_claims={guard.key: occupancy}, current_layer2_facts={})
    assert failed_action_guards(plan, snapshot) == expected


@pytest.mark.spec("CA4-246/S13")
@pytest.mark.parametrize("mode", ALARM)
def test_alarm_modes(mode):
    occupancy = SimpleNamespace(value="present", how=SimpleNamespace(available=True))
    alarm = SimpleNamespace(value=mode, how=SimpleNamespace(available=True))
    assert opening_security_passes(occupancy, alarm, alarm_bound=True) is (mode == "disarmed")


@pytest.mark.spec("CA4-246/S13")
@pytest.mark.parametrize(
    ("occupancy", "alarm", "bound", "expected"),
    [
        (None, None, False, False),
        (SimpleNamespace(value="absent", how=SimpleNamespace(available=True)), None, False, False),
        (
            SimpleNamespace(value="present", how=SimpleNamespace(available=False)),
            None,
            False,
            False,
        ),
        (SimpleNamespace(value="present", how=SimpleNamespace(available=True)), None, False, True),
        (SimpleNamespace(value="present", how=SimpleNamespace(available=True)), None, True, False),
        (
            SimpleNamespace(value="present", how=SimpleNamespace(available=True)),
            SimpleNamespace(value="disarmed", how=SimpleNamespace(available=False)),
            True,
            False,
        ),
        (
            SimpleNamespace(value="present", how=SimpleNamespace(available=True)),
            SimpleNamespace(value="disarmed", how=SimpleNamespace(available=True)),
            True,
            True,
        ),
    ],
)
def test_opening_security_availability_decision(occupancy, alarm, bound, expected):
    assert opening_security_passes(occupancy, alarm, alarm_bound=bound) is expected


@pytest.mark.spec("CA4-246/S12")
def test_fixed_binding_rejects_missing_alarm_ref():
    value = change_set(alarm=True)
    profile = next(edit for edit in value["edits"] if edit["object_kind"] == "guard_profile")
    profile["payload"]["bindings"][1]["canonical_binding"]["alarm_mode"] = None
    assert failure(value) == (
        "invalid_value",
        "/bindings/1/canonical_binding",
        {},
        "layer5",
        "guard_profile",
        "living_occupancy",
    )


@pytest.mark.parametrize("change", ["room", "unbound_alarm", "extra"])
def test_fixed_binding_rejects_other_shapes(change):
    value = change_set()
    profile = next(edit for edit in value["edits"] if edit["object_kind"] == "guard_profile")
    canonical = profile["payload"]["bindings"][1]["canonical_binding"]
    if change == "room":
        canonical["occupancy"]["where"] = {
            "scope": "room",
            "room_id": "living",
            "zone_id": None,
            "room_ids": None,
        }
    elif change == "unbound_alarm":
        canonical["alarm_mode"] = {"fact_type": "security.alarm_mode", "where": CASA}
    else:
        canonical["unexpected"] = True
    code = "invalid_value"
    path = (
        "/bindings/1/canonical_binding/unexpected"
        if change == "extra"
        else "/bindings/1/canonical_binding"
    )
    assert failure(value) == (code, path, {}, "layer5", "guard_profile", "living_occupancy")


@pytest.mark.spec("CA4-246/S13")
@pytest.mark.parametrize(
    ("alarm_value", "available", "expected"),
    [
        ("disarmed", True, ()),
        ("armed_home", True, ("opening_security",)),
        ("armed_away", True, ("opening_security",)),
        ("disarmed", False, ("opening_security",)),
    ],
)
def test_alarm_guard_admission(alarm_value, available, expected):
    plan = load_routine_plans(stage(change_set(alarm=True)).records[3])[0]
    guard = next(item for item in plan.action_guards if item.capability_id == "opening_security")
    occupancy = SimpleNamespace(value="present", how=SimpleNamespace(available=True))
    alarm = SimpleNamespace(value=alarm_value, how=SimpleNamespace(available=available))
    snapshot = SimpleNamespace(
        semantic_claims={guard.key: occupancy}, current_layer2_facts={guard.alarm_key: alarm}
    )
    assert failed_action_guards(plan, snapshot) == expected


def test_alarm_sensor_exact_mapping_stages_and_missing_value_rejects():
    """Layer 2 §2.10 requires exactly eight categorical outputs."""
    value = change_set(alarm=True)
    assert stage(value).registry.sensors.by_id["alarm_mode"].fact_type == "security.alarm_mode"
    changed = copy.deepcopy(value)
    sensor = next(edit for edit in changed["edits"] if edit["object_id"] == "alarm_mode")
    del sensor["payload"]["interpretation"]["mapping"]["armed_vacation"]
    assert failure(changed) == ("invalid_value", "/mapping", {}, "layer2", "sensor", "alarm_mode")


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ("extra", ("invalid_value", "/mapping", {}, "layer2", "sensor", "alarm_mode")),
        ("room", ("invalid_value", "/where", {}, "layer2", "sensor", "alarm_mode")),
        ("attribute", ("invalid_value", "/entity_id", {}, "layer2", "sensor", "alarm_mode")),
    ],
)
def test_alarm_sensor_rejects_wrong_contract(change, expected):
    """Layer 2 §2.10 fixes the alarm Sensor read, place and vocabulary."""
    value = change_set(alarm=True)
    sensor = next(edit for edit in value["edits"] if edit["object_id"] == "alarm_mode")
    if change == "extra":
        sensor["payload"]["interpretation"]["mapping"]["custom"] = "custom"
    elif change == "room":
        sensor["payload"]["where"] = {
            "scope": "room",
            "room_id": "living",
            "zone_id": None,
            "room_ids": None,
        }
    else:
        sensor["payload"]["binding"] = {
            "kind": "attribute_read_binding",
            "entity_id": "alarm_control_panel.house",
            "attribute": "state",
            "source": "attribute",
        }
    assert failure(value) == expected


def test_unmapped_alarm_raw_state_is_unavailable():
    """Layer 2 §2.10 preserves NO_DEFAULT for unknown HA states."""
    interpretation = stage_mapping_interpretation(
        {value: value for value in ALARM}, default=NO_DEFAULT
    )
    assert interpretation.decode("armed_custom_bypass").available is False


def test_second_alarm_sensor_rejects():
    """Layer 2 §2.10 permits at most one alarm mode Sensor."""
    value = change_set(alarm=True)
    second = copy.deepcopy(alarm_edit())
    second["object_id"] = "alarm_other"
    second["payload"]["sensor_id"] = "alarm_other"
    second["payload"]["binding"]["entity_id"] = "alarm_control_panel.other"
    value["edits"].append(second)
    value["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    assert failure(value) == ("duplicate", "/fact_type", {}, "layer2", "sensor", "alarm_other")


def test_fusion_cannot_produce_alarm_mode():
    """Layer 2 §2.10 requires a Sensor, never a Fusion, for alarm mode."""
    value = change_set(alarm=False)
    source = numeric_sensor_edit("alarm_source", CASA)
    rule = hysteresis_edit("alarm_fusion", "alarm_source", CASA)
    rule["payload"]["produces"] = "security.alarm_mode"
    rule["payload"]["inputs"][1]["fact_type"] = "security.alarm_mode"
    value["edits"].extend((source, rule))
    value["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    assert failure(value) == (
        "invalid_value",
        "/produces",
        {},
        "layer2",
        "fusion_rule",
        "alarm_fusion",
    )


@pytest.mark.spec("CA4-246/S12")
def test_alarm_add_breaks_null_guard_and_bootstrap():
    base = stage(change_set())
    preview = successor(base, alarm_edit(), alarm_states())
    expected = ("guard_profile:living_occupancy", "breaking", "opening_security guard")
    assert expected in {
        (entry.consumer_id, entry.classification, entry.cause)
        for entry in preview.impact.entries
        if entry.layer == "layer5"
    }
    archive = read_layer2_definition_archive(
        StoredLayerDefinition(base.records[0].ref, base.records[0].definition_bytes)
    )
    impacts = classify_bootstrap_impacts(
        archive,
        base.records[2],
        base.records[3],
        preview.registry,
        preview.semantic,
        current_invalidated=frozenset(),
    )
    assert expected in {
        (entry.consumer_id, entry.classification, entry.cause)
        for entry in impacts
        if entry.layer == "layer5"
    }


@pytest.mark.spec("CA4-246/S12")
def test_alarm_remove_breaks_guard():
    base = stage(change_set(alarm=True))
    sensor = base.registry.sensors.by_id["alarm_mode"]
    edit = {
        "owner_layer": "layer2",
        "object_kind": "sensor",
        "object_id": "alarm_mode",
        "operation": "remove",
        "expected_fingerprint": object_definition_fingerprint("sensor", sensor),
        "payload": None,
    }
    preview = successor(base, edit, sample_states())
    assert ("guard_profile:living_occupancy", "breaking", "opening_security guard") in {
        (entry.consumer_id, entry.classification, entry.cause)
        for entry in preview.impact.entries
        if entry.layer == "layer5"
    }


@pytest.mark.spec("CA4-246/S12")
def test_alarm_producer_change_is_semantic_only():
    value = change_set(alarm=True)
    base = stage(value)
    sensor = base.registry.sensors.by_id["alarm_mode"]
    payload = copy.deepcopy(
        next(item["payload"] for item in value["edits"] if item["object_id"] == "alarm_mode")
    )
    payload["binding"]["entity_id"] = "alarm_control_panel.other"
    edit = {
        "owner_layer": "layer2",
        "object_kind": "sensor",
        "object_id": "alarm_mode",
        "operation": "replace",
        "expected_fingerprint": object_definition_fingerprint("sensor", sensor),
        "payload": payload,
    }
    old = sample_states()
    alarm = SimpleNamespace(state="disarmed", attributes={}, last_reported=datetime.now(UTC))
    states = SimpleNamespace(
        get=lambda entity: alarm if entity == "alarm_control_panel.other" else old.get(entity)
    )
    preview = successor(base, edit, states)
    expected = ("guard_profile:living_occupancy", "semantic_only", "opening_security guard")
    assert expected in {
        (entry.consumer_id, entry.classification, entry.cause)
        for entry in preview.impact.entries
        if entry.layer == "layer5"
    }
    archive = read_layer2_definition_archive(
        StoredLayerDefinition(base.records[0].ref, base.records[0].definition_bytes)
    )
    unchanged = classify_bootstrap_impacts(
        archive,
        base.records[2],
        base.records[3],
        base.registry,
        base.semantic,
        current_invalidated=frozenset(),
    )
    assert not any(
        entry.consumer_id == "guard_profile:living_occupancy"
        for entry in unchanged
        if entry.layer == "layer5"
    )
    changed = classify_bootstrap_impacts(
        archive,
        base.records[2],
        base.records[3],
        preview.registry,
        preview.semantic,
        current_invalidated=frozenset(),
    )
    assert expected in {
        (entry.consumer_id, entry.classification, entry.cause)
        for entry in changed
        if entry.layer == "layer5"
    }
