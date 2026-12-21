"""Spatial declarations survive archival bytes before fresh HA restaging."""

import json
from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.runtime.declared_context_staging import GuestStayDefaults
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.topology_staging import Opening, stage_topology
from custom_components.heima.v3.runtime.zone_staging import (
    Zone,
    ZoneRoleBinding,
    stage_zones,
)
from custom_components.heima.v3.storage.decode_layer2_spatial import (
    decode_layer2_spatial_definitions,
)
from custom_components.heima.v3.storage.layer2_definition_archive import (
    read_layer2_definition_archive,
)
from custom_components.heima.v3.storage.read_composed_generation import StoredLayerDefinition
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    stage_layer2_registry_record,
)
from tests.v3.support.room_builders import stage_test_registry_candidate, stage_test_rooms


def _archive(room_name="Living"):
    rooms = (
        Room("living", "living", room_name, 0),
        Room("garden", "garden", "Garden", 0, "exterior"),
    )
    zones = (Zone("indoor", "Indoor", frozenset({"living"})),)
    roles = (ZoneRoleBinding("thermal_envelope", "indoor"),)
    openings = (Opening("window", "living", "window", "north", "outside", "Window"),)
    candidate = stage_test_registry_candidate(
        "layer2-g1",
        RegistryDefinitions(
            rooms, zones, roles, openings, (), (), (), (), (), GuestStayDefaults(("living",))
        ),
        RegistryHASnapshot({}, (), frozenset(), frozenset(), {}),
        core_channel_bindings=(),
    )
    record = stage_layer2_registry_record(candidate)
    archive = read_layer2_definition_archive(
        StoredLayerDefinition(record.ref, record.definition_bytes)
    )
    return archive, rooms, zones, roles, openings


def test_spatial_archive_decodes_exact_typed_declarations_and_restages():
    archive, rooms, zones, roles, openings = _archive()
    decoded = decode_layer2_spatial_definitions(archive)
    assert decoded.rooms == tuple(sorted(rooms, key=lambda room: room.ha_area_id))
    assert decoded.zones == zones
    assert decoded.zone_roles == roles
    assert decoded.openings == openings
    staged_rooms = stage_test_rooms(decoded.rooms, ha_area_names={})
    stage_zones(decoded.zones, decoded.zone_roles, rooms=staged_rooms)
    stage_topology(decoded.openings, rooms=staged_rooms)


def test_restart_spatial_restaging_uses_fresh_ha_area_snapshot():
    room = Room("living", "area-living", None, 0)
    candidate = stage_test_registry_candidate(
        "layer2-g1",
        RegistryDefinitions(
            (room,), (), (), (), (), (), (), (), (), GuestStayDefaults(("living",))
        ),
        RegistryHASnapshot({"area-living": "Living"}, (), frozenset(), frozenset(), {}),
        core_channel_bindings=(),
    )
    record = stage_layer2_registry_record(candidate)
    archive = read_layer2_definition_archive(
        StoredLayerDefinition(record.ref, record.definition_bytes)
    )
    decoded = decode_layer2_spatial_definitions(archive)
    assert decoded.rooms == (room,)
    assert stage_test_rooms(decoded.rooms, ha_area_names={}).rooms == decoded.rooms
    fresh = stage_test_rooms(decoded.rooms, ha_area_names={"area-living": "Lounge"})
    assert fresh.rooms == (room,)


def _tamper(archive, edit):
    record = json.loads(archive.definitions_bytes)
    edit(record["$fields"])
    return replace(archive, definitions_bytes=canonical_json_bytes(record))


@pytest.mark.parametrize(
    ("edit", "error"),
    [
        (lambda fields: fields["rooms"][0].update({"$type": "unknown"}), "unknown type"),
        (lambda fields: fields["openings"][0]["$fields"].pop("other_side"), "field set"),
        (
            lambda fields: fields["zones"][0]["$fields"].update({"room_ids": ["living"]}),
            "tagged set",
        ),
        (
            lambda fields: fields["zones"][0]["$fields"].update(
                {"room_ids": {"$set": ["living", "living"]}}
            ),
            "canonical unique",
        ),
    ],
)
def test_unknown_spatial_type_fields_and_membership_reject(edit, error):
    archive, *_ = _archive()
    with pytest.raises(ValueError, match=error):
        decode_layer2_spatial_definitions(_tamper(archive, edit))


def test_forged_archive_section_rejects_duplicate_keys_and_wrong_root_type():
    archive, *_ = _archive()
    with pytest.raises(ValueError, match="duplicate key"):
        decode_layer2_spatial_definitions(replace(archive, definitions_bytes=b'{"a":1,"a":2}'))
    root = json.loads(archive.definitions_bytes)
    root["$type"] = "unknown"
    with pytest.raises(ValueError, match="definition type"):
        decode_layer2_spatial_definitions(
            replace(archive, definitions_bytes=canonical_json_bytes(root))
        )


@given(st.text(alphabet="abc", min_size=1, max_size=10))
@settings(max_examples=15)
def test_property_room_display_names_survive_archive_decode(name):
    archive, *_ = _archive(name)
    decoded = decode_layer2_spatial_definitions(archive)
    assert decoded.rooms[1].display_name == name
