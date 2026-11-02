"""Reproduce the isolated I4i preview rejection before changing lab inputs."""

import copy
import json

from custom_components.heima.v3.runtime.change_set_preview import (
    stage_change_set_preview,
)
from custom_components.heima.v3.runtime.change_set_staging import (
    decode_change_set,
    stage_change_set,
)
from custom_components.heima.v3.runtime.registry_candidate import RegistryHASnapshot
from tests.v3.live_ha.i3_prepare_composition import change_set


def test_two_room_occupancy_composition_stages_for_entity_removal_lab():
    request = change_set()
    for kind, old_id, new_id in (
        ("room", "lab_room", "lab_aux"),
        ("sensor", "lab_motion", "lab_aux_motion"),
        ("fusion", "lab_room_physical", "lab_aux_physical"),
    ):
        source = next(
            item
            for item in request["edits"]
            if item["object_kind"] == kind and item["object_id"] == old_id
        )
        added = copy.deepcopy(source)
        added = json.loads(
            json.dumps(added)
            .replace("lab_room_physical", "lab_aux_physical")
            .replace("lab_motion", "lab_aux_motion")
            .replace("lab_room", "lab_aux")
            .replace("lab-pir", "lab-aux-pir")
            .replace("heima_v3_motion", "heima_v3_aux_motion")
        )
        added["object_id"] = new_id
        if kind == "room":
            added["payload"]["display_name"] = "Aux Room"
        request["edits"].append(added)
    request["edits"].sort(
        key=lambda item: (item["owner_layer"], item["object_kind"], item["object_id"])
    )
    decoded = decode_change_set(request)
    registry = stage_change_set(
        decoded,
        RegistryHASnapshot(
            {}, (), frozenset(), frozenset(), {"light.heima_v3_light": "Lab light"}
        ),
    )
    preview = stage_change_set_preview(registry)
    assert {
        claim.where.room_id
        for claim in preview.semantic.state_claims
        if claim.where.scope == "room"
    } == {"lab_room", "lab_aux"}
