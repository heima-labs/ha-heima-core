"""Shared builders for successor change-set tests."""

import copy
import json
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch

from custom_components.heima.v3.adapters.ha import change_set_snapshot
from custom_components.heima.v3.adapters.ha.reaction_resources import reaction_descriptor_labels
from custom_components.heima.v3.runtime.change_set_preview import stage_change_set_preview
from custom_components.heima.v3.runtime.change_set_staging import stage_change_set
from custom_components.heima.v3.runtime.layer5_definition_json import encode_layer5_definition
from custom_components.heima.v3.runtime.object_definition_fingerprint import (
    object_definition_fingerprint,
)
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from tests.v3.support.first_start_builders import (
    physical_room_change_set,
    sample_states,
    stage_first_start_change_set,
)
from tests.v3.support.occupancy_builders import hysteresis_edit, numeric_sensor_edit


def successor_base():
    original = with_admin_copy(physical_room_change_set())
    original["edits"] = [
        item for item in original["edits"] if item["object_kind"] not in ("actuator", "opening")
    ]
    return stage_change_set_preview(
        stage_first_start_change_set(original, area_names={}, states=sample_states()),
        labels=reaction_descriptor_labels(),
    ), original


def with_admin_copy(original):
    room = {"scope": "room", "room_id": "living", "zone_id": None, "room_ids": None}
    original["edits"].append(numeric_sensor_edit("illuminance", room))
    fusion = hysteresis_edit("living_motion_copy", "illuminance", room)
    fusion["payload"]["stability"] = {
        "kind": "stability",
        "to_true": None,
        "to_false": {"seconds": 0.04},
        "unavailable_grace": None,
    }
    original["edits"].append(fusion)
    original["edits"].sort(
        key=lambda edit: (edit["owner_layer"], edit["object_kind"], edit["object_id"])
    )
    return original


def layer5_replace_reaction(active, reaction_id, payload=None):
    definition = next(
        item
        for item in json.loads(active.records[3].definition_bytes)["definitions"]
        if item["reaction_id"] == reaction_id
    )
    return {
        "owner_layer": "layer5",
        "object_kind": "reaction",
        "object_id": reaction_id,
        "operation": "replace",
        "expected_fingerprint": object_definition_fingerprint("reaction", definition),
        "payload": copy.deepcopy(
            encode_layer5_definition("reaction", definition) if payload is None else payload
        ),
    }


def successor_edit(kind, object_id, previous, operation, payload):
    return {
        "owner_layer": "layer2",
        "object_kind": kind,
        "object_id": object_id,
        "operation": operation,
        "expected_fingerprint": object_definition_fingerprint(kind, previous),
        "payload": payload,
    }


def stage_decoded_change_set(decoded, *, with_person=False, person_source=None):
    area_registry = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))
    with patch.object(change_set_snapshot, "import_module", return_value=area_registry):
        snapshot = change_set_snapshot.snapshot_registry_ha(
            SimpleNamespace(states=sample_states()),
            sensors=decoded.definitions.sensors,
            actuators=decoded.definitions.actuators,
        )
    if with_person:
        snapshot = replace(
            snapshot,
            person_sources=(person_source or HAPersonSource("p", "person.p", 0),),
            user_ids=frozenset({"u"}),
        )
    return stage_change_set(decoded, snapshot)
