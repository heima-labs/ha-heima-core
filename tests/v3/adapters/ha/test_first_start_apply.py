"""First-install apply is atomic, reviewed and installs only after durable completion."""

from sqlite3 import connect
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha.first_start_change_set import (
    stage_first_start_change_set,
)
from custom_components.heima.v3.adapters.ha.first_start_preview import stage_first_start_preview
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.storage.read_composed_generation import (
    read_latest_composed_generation,
)


def _preview():
    edit = {
        "owner_layer": "layer2",
        "object_kind": "room",
        "object_id": "living",
        "operation": "add",
        "expected_fingerprint": None,
        "payload": {
            "room_id": "living",
            "ha_area_id": None,
            "display_name": "Living",
            "floor": 0,
            "enclosure": "interior",
        },
    }
    registry = stage_first_start_change_set(
        {"base_composed_generation_id": None, "edits": [edit]},
        area_names={},
        states=SimpleNamespace(get=lambda _entity_id: None),
    )
    return stage_first_start_preview(registry)


@pytest.mark.asyncio
async def test_apply_checks_reviewed_fingerprint_before_sql_and_installs_after_commit(tmp_path):
    path = tmp_path / "heima.sqlite3"
    runtime = await start_ha_runtime(path)
    try:
        preview = _preview()
        with pytest.raises(ValueError, match="fingerprint"):
            await runtime.commit_first_start(
                preview,
                actor_ref="admin-1",
                operation_id="op-1",
                change_set_fingerprint="edit-set-1",
                reviewed_fingerprint="wrong",
            )
        assert runtime.active_composition is None
        with connect(path) as connection:
            connection.execute("BEGIN")
            assert read_latest_composed_generation(connection) is None

        manifest = await runtime.commit_first_start(
            preview,
            actor_ref="admin-1",
            operation_id="op-1",
            change_set_fingerprint="edit-set-1",
            reviewed_fingerprint=preview.impact.fingerprint,
        )
        assert runtime.active_composition is not None
        assert runtime.active_composition.producers.manifest == manifest
        with connect(path) as connection:
            connection.execute("BEGIN")
            stored = read_latest_composed_generation(connection)
            assert stored is not None
            assert stored.manifest == manifest

        assert (
            runtime.replay_first_start("op-1", "edit-set-1", "admin-1", preview.impact.fingerprint)
            == manifest
        )
        with pytest.raises(ValueError, match="base is no longer active"):
            await runtime.commit_first_start(
                preview,
                actor_ref="admin-1",
                operation_id="op-2",
                change_set_fingerprint="edit-set-1",
                reviewed_fingerprint=preview.impact.fingerprint,
            )
    finally:
        await runtime.aclose()
