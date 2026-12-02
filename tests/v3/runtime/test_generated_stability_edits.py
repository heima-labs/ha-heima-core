"""Successor edits retain only Stability on core-derived Fusion rules."""

from copy import deepcopy

import pytest

from custom_components.heima.v3.adapters.ha.reaction_resources import reaction_descriptor_labels
from custom_components.heima.v3.runtime.change_set_preview import stage_change_set_preview
from custom_components.heima.v3.runtime.core_formula_bootstrap import (
    build_core_formula_registry,
    build_initial_core_unit_registry,
)
from custom_components.heima.v3.runtime.layer2_definition_json import encode_layer2_definition
from custom_components.heima.v3.runtime.object_definition_fingerprint import (
    object_definition_fingerprint,
)
from custom_components.heima.v3.runtime.registry_candidate import RegistryHASnapshot
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.successor_change_set import decode_successor_change_set
from custom_components.heima.v3.storage.layer2_definition_archive import (
    read_layer2_definition_archive,
)
from custom_components.heima.v3.storage.read_composed_generation import StoredLayerDefinition
from custom_components.heima.v3.storage.restage_supported_layer2_archive import (
    restage_supported_layer2_archive,
)
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    stage_layer2_registry_record,
)
from tests.v3.support.successor_builders import stage_decoded_change_set, successor_base


def _edit(active, rule_id="room_occupancy.living", *, seconds=15, operation="replace"):
    rule = active.registry.fusions.by_id[rule_id]
    payload = encode_layer2_definition("fusion_rule", rule)
    payload["stability"]["to_false"] = {"seconds": seconds}
    return {
        "owner_layer": "layer2",
        "object_kind": "fusion_rule",
        "object_id": rule_id,
        "operation": operation,
        "expected_fingerprint": object_definition_fingerprint("fusion_rule", rule),
        "payload": payload if operation == "replace" else None,
    }


def _decode(active, edit):
    return decode_successor_change_set(
        {
            "base_composed_generation_id": active.producers.manifest.composed_generation_id,
            "edits": [edit],
        },
        active,
    )


def _preview(decoded):
    return stage_change_set_preview(
        stage_decoded_change_set(decoded), labels=reaction_descriptor_labels()
    )


@pytest.mark.spec("CA4-203/S1")
@pytest.mark.spec("CA4-203/S6")
def test_room_stability_edit_and_restore_default():
    active, _ = successor_base()
    decoded = _decode(active, _edit(active))
    assert decoded.definitions.generated_stability["room_occupancy.living"].to_false.seconds == 15
    assert [field["field_path"] for field in decoded.changes[0]["fields"]] == [
        "/stability/to_false/seconds"
    ]
    successor = _preview(decoded)
    assert (
        successor.registry.fusions.by_id["room_occupancy.living"].stability.to_false.seconds == 15
    )
    restored = _decode(successor, _edit(successor, seconds=120))
    assert restored.definitions.generated_stability == {}
    original = _preview(restored)
    assert (
        original.registry.fusions.by_id["room_occupancy.living"].stability.to_false.seconds == 120
    )


@pytest.mark.spec("CA4-203/S3")
@pytest.mark.spec("CA4-194/S14")
def test_generated_rule_rejects_non_stability_field():
    active, _ = successor_base()
    edit = _edit(active)
    edit["payload"]["strategy"]["configuration"]["true_threshold"] = 0.5
    with pytest.raises(StagingFailure) as error:
        _decode(active, edit)
    assert (error.value.code, error.value.field_path) == ("unsupported", "/strategy")


@pytest.mark.spec("CA4-203/S4")
def test_generated_rule_add_and_remove_conflict():
    active, _ = successor_base()
    remove = _edit(active, operation="remove")
    with pytest.raises(StagingFailure) as error:
        _decode(active, remove)
    assert (error.value.code, error.value.field_path) == ("conflict", None)
    add = deepcopy(remove)
    add.update(object_id="room_occupancy.studio", operation="add", expected_fingerprint=None)
    with pytest.raises(StagingFailure) as error:
        _decode(active, add)
    assert (error.value.code, error.value.field_path) == ("conflict", "/fusion_id")


@pytest.mark.spec("CA4-203/S5")
def test_generated_rule_stale_fingerprint_conflicts():
    active, _ = successor_base()
    edit = _edit(active)
    edit["expected_fingerprint"] = "0" * 64
    with pytest.raises(StagingFailure) as error:
        _decode(active, edit)
    assert (error.value.code, error.value.field_path) == ("conflict", "/expected_fingerprint")


@pytest.mark.spec("CA4-203/S2")
@pytest.mark.spec("CA4-196/S12")
def test_new_room_sensor_rederives_rule_and_keeps_override():
    active, _ = successor_base()
    edited = _preview(_decode(active, _edit(active)))
    payload = encode_layer2_definition("sensor", active.registry.sensors.by_id["motion"])
    payload["sensor_id"] = "motion_second"
    payload["binding"]["entity_id"] = "binary_sensor.casa_motion"
    payload["fact_type"] = "occupancy.evidence.motion.motion_second"
    payload["correlation_group"] = "motion_second"
    add = {
        "owner_layer": "layer2",
        "object_kind": "sensor",
        "object_id": "motion_second",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": payload,
    }
    successor = _preview(_decode(edited, add))
    rule = successor.registry.fusions.by_id["room_occupancy.living"]
    assert len(rule.inputs) == 3
    assert rule.inputs[-1].previous_cycle
    assert rule.stability.to_false.seconds == 15


@pytest.mark.spec("CA4-203/S7")
def test_last_room_sensor_removal_drops_override():
    active, _ = successor_base()
    edited = _preview(_decode(active, _edit(active)))
    sensor = edited.registry.sensors.by_id["motion"]
    remove = {
        "owner_layer": "layer2",
        "object_kind": "sensor",
        "object_id": "motion",
        "operation": "remove",
        "expected_fingerprint": object_definition_fingerprint("sensor", sensor),
        "payload": None,
    }
    absent = _preview(_decode(edited, remove))
    assert "room_occupancy.living" not in absent.registry.generated_ids
    assert "generated_stability" not in absent.registry.definition_bytes.decode()
    payload = encode_layer2_definition("sensor", active.registry.sensors.by_id["motion"])
    add = {**remove, "operation": "add", "expected_fingerprint": None, "payload": payload}
    restored = _preview(_decode(absent, add))
    assert (
        restored.registry.fusions.by_id["room_occupancy.living"].stability.to_false.seconds == 120
    )


@pytest.mark.spec("CA4-203/S8")
@pytest.mark.spec("CA4-194/S13")
def test_casa_rule_accepts_stability_override():
    active, source = successor_base()
    edit = _edit(active, "casa_occupancy")
    edit["payload"]["stability"]["to_false"] = None
    edit["payload"]["stability"]["unavailable_grace"] = {"seconds": 30}
    edited = _preview(_decode(active, edit))
    room = deepcopy(next(item for item in source["edits"] if item["object_kind"] == "room"))
    room["object_id"] = room["payload"]["room_id"] = "kitchen"
    room["payload"]["display_name"] = "Kitchen"
    sensor_payload = encode_layer2_definition("sensor", active.registry.sensors.by_id["motion"])
    sensor_payload["sensor_id"] = "kitchen_motion"
    sensor_payload["binding"]["entity_id"] = "binary_sensor.casa_motion"
    sensor_payload["where"]["room_id"] = "kitchen"
    sensor_payload["fact_type"] = "occupancy.evidence.motion.kitchen_motion"
    sensor_payload["correlation_group"] = "kitchen_motion"
    sensor = {
        "owner_layer": "layer2",
        "object_kind": "sensor",
        "object_id": "kitchen_motion",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": sensor_payload,
    }
    request = {
        "base_composed_generation_id": edited.producers.manifest.composed_generation_id,
        "edits": [room, sensor],
    }
    candidate = stage_decoded_change_set(decode_successor_change_set(request, edited))
    assert candidate.fusions.by_id["casa_occupancy"].stability.unavailable_grace.seconds == 30
    assert len(candidate.fusions.by_id["casa_occupancy"].inputs) == 2


@pytest.mark.spec("CA4-203/S11")
def test_generated_edit_restages_from_archive_byte_identically():
    active, _ = successor_base()
    candidate = stage_decoded_change_set(_decode(active, _edit(active)))
    record = stage_layer2_registry_record(candidate)
    archive = read_layer2_definition_archive(
        StoredLayerDefinition(record.ref, record.definition_bytes)
    )
    snapshot = RegistryHASnapshot(
        {}, (), frozenset(), frozenset(), {}, {"sensor.illuminance": "lx"}
    )
    restored = restage_supported_layer2_archive(
        archive,
        snapshot,
        core_channel_bindings=(),
        unit_registry=build_initial_core_unit_registry(),
        formulas=build_core_formula_registry(),
    )
    assert restored.definition_bytes == candidate.definition_bytes
    assert restored.fusions.by_id["room_occupancy.living"].stability.to_false.seconds == 15
