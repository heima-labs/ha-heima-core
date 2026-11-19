"""Dry-run the I4i lab change sets through the real staging and commit paths.

A fixture error in the lab scenario (for example a duplicate effective Room name)
fails here instead of costing a live lab run.
"""

import pytest

pytestmark = pytest.mark.usefixtures("fast_room_exit")


from custom_components.heima.v3.adapters.ha.reaction_resources import reaction_descriptor_labels
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.runtime.change_set_preview import (
    stage_change_set_preview,
)
from custom_components.heima.v3.runtime.change_set_staging import (
    decode_change_set,
    fingerprint_change_set,
    stage_change_set,
)
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.registry_candidate import RegistryHASnapshot
from custom_components.heima.v3.runtime.successor_change_set import (
    decode_successor_change_set,
)
from tests.v3.live_ha.i4i_acceptance import (
    FIRST_START_OPERATION,
    add_aux_motion,
    first_start_change_set,
    successor_change_sets,
)
from tests.v3.live_ha.lab_session import CONFIG

PERSON_ID = "lab_resident_person"
USER_ID = "lab-resident-user"


def _snapshot():
    return RegistryHASnapshot(
        {},
        (HAPersonSource(PERSON_ID, "person.heima_lab_resident", 0),),
        frozenset({USER_ID}),
        frozenset(),
        {"light.heima_v3_light": "Heima V3 light"},
    )


async def _commit_successor(runtime, change_set, operation_id):
    active = runtime.active_composition
    decoded = decode_successor_change_set(change_set, active)
    preview = stage_change_set_preview(
        stage_change_set(decoded, _snapshot()),
        stored_layer5=active.records[3],
        active=active,
        base_composed_generation_id=change_set["base_composed_generation_id"],
        labels=reaction_descriptor_labels(),
    )
    assert preview.impact.base_composed_generation_id == change_set["base_composed_generation_id"]
    return await runtime.commit_successor(
        preview,
        base_composed_generation_id=change_set["base_composed_generation_id"],
        actor_ref="lab-admin",
        operation_id=operation_id,
        change_set_fingerprint=fingerprint_change_set(change_set),
        reviewed_fingerprint=preview.impact.fingerprint,
    )


def test_lab_configuration_adds_the_auxiliary_motion_source_once():
    configured = add_aux_motion((CONFIG / "configuration.yaml").read_text())
    assert configured.count("heima_v3_aux_motion:") == 1
    assert configured.count("unique_id: heima_v3_aux_motion") == 1


@pytest.mark.asyncio
async def test_i4i_lab_first_start_rename_and_removal_stage_and_commit(tmp_path):
    request = first_start_change_set(PERSON_ID, USER_ID)
    decoded = decode_change_set(request)
    preview = stage_change_set_preview(
        stage_change_set(decoded, _snapshot()),
        layer5_edits=decoded.layer5_edits,
        labels=reaction_descriptor_labels(),
    )
    assert {
        claim.where.room_id
        for claim in preview.semantic.state_claims
        if claim.where.scope == "room"
    } == {"lab_room", "lab_aux"}
    runtime = await start_ha_runtime(tmp_path / "lab.sqlite3")
    try:
        first = await runtime.commit_first_start(
            preview,
            actor_ref="lab-admin",
            operation_id=FIRST_START_OPERATION,
            change_set_fingerprint=fingerprint_change_set(request),
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        rename, remove = successor_change_sets(request, first.composed_generation_id)
        renamed = await _commit_successor(runtime, rename, "lab-rename")
        rooms = runtime.active_composition.registry.rooms
        assert rooms.by_id["lab_room"].display_name == "Lounge"
        remove = dict(remove, base_composed_generation_id=renamed.composed_generation_id)
        await _commit_successor(runtime, remove, "lab-remove")
        assert runtime.active_composition.registry.rooms.room_ids == frozenset({"lab_room"})
    finally:
        await runtime.aclose()
