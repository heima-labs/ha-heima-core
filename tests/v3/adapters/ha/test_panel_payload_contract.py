"""Panel-built payloads pass the real backend staging, preview and first-start commit.

The admin panel and the backend share the CA4-193 definition encoding. Node and Python
unit tests each check one side; this test builds a change set with the panel's own form
functions (`frontend/src/forms.js`) and stages it through the backend, so an encoding
drift between the two fails the V3 gates.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from custom_components.heima.v3.adapters.ha.reaction_resources import reaction_descriptor_labels
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.runtime.change_set_preview import stage_change_set_preview
from custom_components.heima.v3.runtime.change_set_staging import (
    fingerprint_change_set,
    stage_change_set,
)
from custom_components.heima.v3.runtime.person_producers import HAPersonSource
from custom_components.heima.v3.runtime.reaction_descriptors import (
    REGISTERED_REACTION_DESCRIPTORS,
)
from custom_components.heima.v3.runtime.registry_candidate import RegistryHASnapshot
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.successor_change_set import decode_successor_change_set
from tests.v3.support.room_builders import room_inputs

BUILDER = Path(__file__).parents[2] / "support" / "panel_change_set.mjs"
SNAPSHOT = RegistryHASnapshot(
    {},
    (HAPersonSource("resident", "person.resident", 1),),
    frozenset({"resident-user"}),
    frozenset(),
    {"light.cucina": "Cucina", "light.cucina_finestra_cucina": "Cucina finestra"},
    {"sensor.sensore_cucina_illuminance": "lx"},
)


def _panel_change_set(tmp_path: Path, casa: str) -> dict[str, object]:
    node = shutil.which("node")
    assert node is not None, "Node is required for the panel payload contract test"
    descriptors = tmp_path / "descriptors.json"
    descriptors.write_text(
        json.dumps(
            [
                descriptor.admin_projection()
                for descriptor in REGISTERED_REACTION_DESCRIPTORS
                if "admin_direct" in descriptor.authoring_modes
            ]
        )
    )
    result = subprocess.run(
        [node, str(BUILDER), str(descriptors), casa],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


@pytest.mark.asyncio
@pytest.mark.spec("CA4-194/S16")
@pytest.mark.parametrize("casa", ["motion", "person"])
async def test_panel_built_kitchen_change_set_stages_and_commits(tmp_path, casa):
    change_set = _panel_change_set(tmp_path, casa)
    kinds = {edit["object_kind"] for edit in change_set["edits"]}
    assert kinds == {
        "room",
        "sensor",
        "actuator",
        "fusion_rule",
        "person",
        "guard_profile",
        "reaction",
    }
    runtime = await start_ha_runtime(tmp_path / "contract.sqlite3")
    try:
        room_edit = next(edit for edit in change_set["edits"] if edit["object_kind"] == "room")
        room_id = room_edit["payload"]["room_id"]
        inventory, _ = room_inputs((Room(room_id, room_id, None, 0),))
        base = await runtime.commit_system_reconciliation(
            inventory,
            SNAPSHOT,
            base_composed_generation_id=None,
            operation_id=f"panel-room-{casa}",
        )
        change_set["base_composed_generation_id"] = base.composed_generation_id
        change_set["edits"] = [
            edit for edit in change_set["edits"] if edit["object_kind"] != "room"
        ]
        active = runtime.active_composition
        assert active is not None
        decoded = decode_successor_change_set(change_set, active)
        preview = stage_change_set_preview(
            stage_change_set(decoded, SNAPSHOT),
            layer5_edits=decoded.layer5_edits,
            labels=reaction_descriptor_labels(),
            active=active,
            stored_layer5=active.records[3],
            base_composed_generation_id=base.composed_generation_id,
        )
        manifest = await runtime.commit_successor(
            preview,
            base_composed_generation_id=base.composed_generation_id,
            actor_ref="panel-contract",
            operation_id=f"panel-contract-{casa}",
            change_set_fingerprint=fingerprint_change_set(change_set),
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        assert manifest.composed_generation_id.startswith("composed-")
    finally:
        await runtime.aclose()
