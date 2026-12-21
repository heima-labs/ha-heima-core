"""Dry-run the I4i lab change sets through the real staging and commit paths.

A fixture error in the lab scenario (for example a duplicate effective Room name)
fails here instead of costing a live lab run.
"""

import pytest

pytestmark = pytest.mark.usefixtures("fast_room_exit")


from custom_components.heima.v3.adapters.ha.reaction_resources import reaction_descriptor_labels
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
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.runtime.successor_change_set import (
    decode_successor_change_set,
)
from tests.v3.live_ha.i4i_acceptance import (
    add_aux_motion,
    first_start_change_set,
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


def test_i4i_lab_authored_room_change_set_is_rejected():
    request = first_start_change_set(PERSON_ID, USER_ID)
    with pytest.raises(StagingFailure) as failure:
        decode_change_set(request)
    assert (failure.value.code, failure.value.object_kind, failure.value.field_path) == (
        "conflict",
        "room",
        "/object_kind",
    )
