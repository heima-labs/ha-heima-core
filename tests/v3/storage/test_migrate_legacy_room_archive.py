"""Released-beta Room archives gain stored derivation inputs on code upgrade."""

import json
from hashlib import sha256
from pathlib import Path

import pytest

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.generations import LayerGenerationRef
from custom_components.heima.v3.runtime.registry_candidate import RegistryHASnapshot
from custom_components.heima.v3.storage.decode_layer2_inventory import decode_layer2_inventory
from custom_components.heima.v3.storage.decode_layer2_spatial import (
    decode_layer2_spatial_definitions,
)
from custom_components.heima.v3.storage.layer2_definition_archive import (
    read_layer2_definition_archive,
)
from custom_components.heima.v3.storage.migrate_legacy_room_archive import (
    migrate_legacy_room_archive,
)
from custom_components.heima.v3.storage.read_composed_generation import StoredLayerDefinition
from custom_components.heima.v3.storage.restage_supported_layer2_archive import (
    stage_supported_layer2_archive,
)
from tests.v3.runtime.test_ambient_dark_guard import _dark_change_set, _stage
from tests.v3.support.first_start_builders import routine_change_set, stage_routine

_FIXTURE = Path(__file__).parents[1] / "fixtures" / "layer2_beta_room_archive.json"


def _archive_from_root(root):
    raw = canonical_json_bytes(root)
    return read_layer2_definition_archive(
        StoredLayerDefinition(
            LayerGenerationRef("layer2", "layer2-beta-test", sha256(raw).hexdigest()), raw
        )
    )


def test_beta_room_archive_migrates_valid_room_and_invalidates_orphan_dependents():
    raw = _FIXTURE.read_bytes().strip()
    digest = sha256(raw).hexdigest()
    archive = read_layer2_definition_archive(
        StoredLayerDefinition(LayerGenerationRef("layer2", "layer2-beta-fixture", digest), raw)
    )
    migrated, invalidated = migrate_legacy_room_archive(archive)
    assert invalidated == (("room", "orphan"), ("zone", "orphan_zone"))
    decoded = decode_layer2_inventory(migrated)
    assert decoded.snapshot.areas == (("living", None),)
    assert decoded.answers[0].values == {
        "/display_name": "Living",
        "/floor": 0,
        "/enclosure": "interior",
    }
    spatial = decode_layer2_spatial_definitions(migrated)
    assert (
        spatial.rooms
        == stage_supported_layer2_archive(
            migrated,
            RegistryHASnapshot({}, (), frozenset(), frozenset(), {}),
            core_channel_bindings=(),
        ).rooms.rooms
    )
    assert tuple(room.room_id for room in spatial.rooms) == ("living",)
    assert spatial.zones == ()


def test_beta_migration_removes_direct_dependents_and_retains_unaffected_rows():
    preview = stage_routine(routine_change_set(), area_names={"living": "Living", "aux": "Aux"})
    root = json.loads(preview.records[0].definition_bytes)
    fields = root["definitions"]["$fields"]
    del fields["inventory_snapshot"]
    del fields["derivation_answers"]
    next(room for room in fields["rooms"] if room["$fields"]["room_id"] == "living")["$fields"][
        "ha_area_id"
    ] = None
    door = json.loads(json.dumps(fields["openings"][0]))
    door["$fields"].update(opening_id="door", room_id="aux", other_side="living")
    fields["openings"].append(door)
    fields["guest_stay_defaults"]["$fields"]["guest_room_ids"] = ["aux", "living"]
    migrated, invalidated = migrate_legacy_room_archive(_archive_from_root(root))
    assert invalidated == (
        ("room", "living"),
        ("opening", "window"),
        ("opening", "door"),
        ("sensor", "motion"),
        ("actuator", "lamp"),
    )
    result = json.loads(migrated.definitions_bytes)["$fields"]
    assert [item["$fields"]["room_id"] for item in result["rooms"]] == ["aux"]
    assert result["openings"] == []
    assert len(result["sensors"]) == 1
    assert result["guest_stay_defaults"]["$fields"]["guest_room_ids"] == ["aux"]


def test_beta_migration_keeps_later_valid_room_after_orphan():
    root = json.loads(_FIXTURE.read_bytes())
    fields = root["definitions"]["$fields"]
    fields["rooms"].reverse()
    migrated, invalidated = migrate_legacy_room_archive(_archive_from_root(root))
    assert invalidated == (("room", "orphan"), ("zone", "orphan_zone"))
    assert decode_layer2_inventory(migrated).snapshot.areas == (("living", None),)


@pytest.mark.parametrize("area_id", ["", "living", 7])
def test_beta_migration_rejects_invalid_area_identity(area_id):
    root = json.loads(_FIXTURE.read_bytes())
    rooms = root["definitions"]["$fields"]["rooms"]
    rooms[1]["$fields"]["ha_area_id"] = area_id
    with pytest.raises(ValueError, match="invalid HA area identity"):
        migrate_legacy_room_archive(_archive_from_root(root))


def test_beta_migration_sorts_answers_by_area_id():
    root = json.loads(_FIXTURE.read_bytes())
    rooms = root["definitions"]["$fields"]["rooms"]
    rooms[1]["$fields"]["ha_area_id"] = "alpha"
    migrated, invalidated = migrate_legacy_room_archive(_archive_from_root(root))
    assert invalidated == ()
    assert [answer.key.source_id for answer in decode_layer2_inventory(migrated).answers] == [
        "alpha",
        "living",
    ]


def test_beta_migration_invalidates_fusion_with_orphan_room_input():
    preview = _stage(_dark_change_set(), area_names={"living": "Living", "aux": "Aux"})
    root = json.loads(preview.records[0].definition_bytes)
    fields = root["definitions"]["$fields"]
    del fields["inventory_snapshot"]
    del fields["derivation_answers"]
    fields["fusions"][0]["$fields"]["where"]["$fields"]["room_id"] = "aux"
    next(room for room in fields["rooms"] if room["$fields"]["room_id"] == "living")["$fields"][
        "ha_area_id"
    ] = None
    _, invalidated = migrate_legacy_room_archive(_archive_from_root(root))
    assert ("fusion_rule", "living_dark") in invalidated


def test_beta_migration_keeps_outside_opening_sentinel():
    root = json.loads(_FIXTURE.read_bytes())
    fields = root["definitions"]["$fields"]
    fields["rooms"][1]["$fields"]["room_id"] = "outside"
    fields["zones"] = []
    fields["openings"] = [
        {"$fields": {"opening_id": "window", "room_id": "living", "other_side": "outside"}}
    ]
    migrated, invalidated = migrate_legacy_room_archive(_archive_from_root(root))
    assert invalidated == (("room", "outside"),)
    assert len(json.loads(migrated.definitions_bytes)["$fields"]["openings"]) == 1
