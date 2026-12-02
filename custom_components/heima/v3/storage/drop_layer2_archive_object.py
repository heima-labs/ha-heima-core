"""Remove one rejected archived declaration before the next bootstrap staging pass."""

from dataclasses import replace
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from .layer2_definition_archive import Layer2DefinitionArchive
from .read_composed_generation import _decode

_INVENTORY = {
    "room": ("rooms", "room_id"),
    "zone": ("zones", "zone_id"),
    "opening": ("openings", "opening_id"),
    "person": ("persons", "ha_person_id"),
    "sensor": ("sensors", "sensor_id"),
    "fusion_rule": ("fusions", "fusion_id"),
    "actuator": ("actuators", "actuator_id"),
}


def drop_layer2_archive_object(
    archive: Layer2DefinitionArchive, kind: str, object_id: str
) -> Layer2DefinitionArchive:
    """Keep the original archive intact; the result is an input to fresh staging."""
    inventory, field = _INVENTORY[kind]
    root = cast(dict[str, object], _decode(archive.definitions_bytes))
    fields = cast(dict[str, object], root["$fields"])
    objects = cast(list[dict[str, object]], fields[inventory])

    def identity(item: dict[str, object]) -> object:
        data = cast(dict[str, object], item["$fields"])
        if kind == "sensor":
            source = cast(dict[str, object], data["sensor_input"])
            read = cast(dict[str, object], source["$fields"])
            staged_read = cast(dict[str, object], read["read"])
            return cast(dict[str, object], staged_read["$fields"])["sensor_id"]
        return data[field]

    retained = [item for item in objects if identity(item) != object_id]
    if len(retained) != len(objects) - 1:
        raise ValueError("Rejected archived object has no unique declaration")
    fields[inventory] = retained
    if kind == "person" and "person_sources" in fields:
        fields["person_sources"] = [
            item
            for item in cast(list[dict[str, object]], fields["person_sources"])
            if cast(dict[str, object], item["$fields"])["ha_person_id"] != object_id
        ]
    return replace(archive, definitions_bytes=canonical_json_bytes(root))
