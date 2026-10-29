"""One first-install edit set stages cross-referenced Layer-2 declarations."""

from types import SimpleNamespace
from unittest.mock import patch

import pytest

from custom_components.heima.v3.adapters.ha import change_set_snapshot
from custom_components.heima.v3.runtime.change_set_preview import (
    stage_change_set_preview as stage_first_start_preview,
)
from custom_components.heima.v3.runtime.change_set_staging import (
    decode_change_set,
    stage_change_set,
)


def stage_first_start_change_set(change_set, *, area_names, states):
    decoded = decode_change_set(change_set)
    area_registry = SimpleNamespace(
        async_get=lambda _hass: SimpleNamespace(
            areas={key: SimpleNamespace(name=name) for key, name in area_names.items()}
        )
    )
    with patch.object(change_set_snapshot, "import_module", return_value=area_registry):
        snapshot = change_set_snapshot.snapshot_registry_ha(
            SimpleNamespace(states=states),
            sensors=decoded.definitions.sensors,
            actuators=decoded.definitions.actuators,
        )
    return stage_change_set(decoded, snapshot)


def _edit(kind, object_id, payload):
    return {
        "owner_layer": "layer2",
        "object_kind": kind,
        "object_id": object_id,
        "operation": "add",
        "expected_fingerprint": None,
        "payload": payload,
    }


def _change_set():
    return {
        "base_composed_generation_id": None,
        "edits": [
            _edit(
                "actuator",
                "lamp",
                {
                    "actuator_id": "lamp",
                    "entity_id": "light.lamp",
                    "where": {"scope": "room", "room_id": "living"},
                    "channels": [
                        {
                            "controlled_channel": "on_off",
                            "channel_kind": "binary",
                            "observable_state_contract_id": "binary_state_v1",
                            "actuation_adapter_id": "ha_binary_v1",
                            "hold_scope": "channel",
                        }
                    ],
                },
            ),
            _edit(
                "opening",
                "window",
                {
                    "opening_id": "window",
                    "room_id": "living",
                    "type": "window",
                    "orientation": "east",
                    "other_side": "outside",
                    "display_name": None,
                },
            ),
            _edit(
                "room",
                "living",
                {
                    "room_id": "living",
                    "ha_area_id": None,
                    "display_name": "Living",
                    "floor": 0,
                    "enclosure": "interior",
                },
            ),
            _edit(
                "sensor",
                "motion",
                {
                    "sensor_id": "motion",
                    "entity_id": "binary_sensor.motion",
                    "where": {"scope": "room", "room_id": "living"},
                    "fact_type": "occupancy.evidence.motion.motion",
                    "mapping": {"on": True, "off": False},
                    "default": False,
                    "physical_evidence_admission": "immediate",
                    "correlation_group": "pir-living",
                    "recovery_observation": "observed",
                },
            ),
        ],
    }


def _states():
    lamp = SimpleNamespace(state="off", attributes={"friendly_name": "Lamp"})
    motion = SimpleNamespace(state="off", attributes={})
    items = {"light.lamp": lamp, "binary_sensor.motion": motion}
    return SimpleNamespace(get=items.get)


def test_full_first_start_set_stages_room_motion_and_light_together():
    candidate = stage_first_start_change_set(_change_set(), area_names={}, states=_states())
    assert candidate.rooms.room_ids == frozenset({"living"})
    assert candidate.topology.by_opening_id["window"].room_id == "living"
    assert candidate.sensors.by_id["motion"].fact_type == "occupancy.evidence.motion.motion"
    assert candidate.actuators.by_id["lamp"].entity_id == "light.lamp"
    assert len(candidate.definition_fingerprint) == 64


def test_missing_light_and_stale_first_start_base_reject():
    change_set = _change_set()
    with pytest.raises(ValueError, match="absent from staging snapshot"):
        stage_first_start_change_set(
            change_set, area_names={}, states=SimpleNamespace(get=lambda _id: None)
        )
    change_set["base_composed_generation_id"] = "old"
    with pytest.raises(ValueError, match="base must be null"):
        stage_first_start_change_set(change_set, area_names={}, states=_states())


def test_complete_preview_stages_five_layers_and_exact_producer_claims():
    registry = stage_first_start_change_set(_change_set(), area_names={}, states=_states())
    preview = stage_first_start_preview(registry)
    assert tuple(record.ref.layer for record in preview.records) == (
        "layer2",
        "layer3",
        "layer4",
        "layer5",
        "layer6",
    )
    assert preview.impact.base_composed_generation_id is None
    assert preview.impact.entries == ()
    assert preview.producers.manifest.layers == tuple(record.ref for record in preview.records)
    assert len(preview.producers.composition.state_claims) == 5
