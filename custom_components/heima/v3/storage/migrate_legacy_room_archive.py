"""Upgrade released-beta Layer-2 Room archives to stored HA derivation inputs."""

from dataclasses import replace
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..runtime.ha_inventory_snapshot import DerivationAnswer, DerivationKey, HaInventorySnapshot
from ..runtime.registry_definition_fingerprint import project_registry_definition
from .layer2_definition_archive import Layer2DefinitionArchive
from .read_composed_generation import _decode


def migrate_legacy_room_archive(
    archive: Layer2DefinitionArchive,
) -> tuple[Layer2DefinitionArchive, tuple[tuple[str, str], ...]]:
    """Store beta Room sources and answers, removing Rooms without a source key."""
    root = cast(dict[str, object], _decode(archive.definitions_bytes))
    fields = cast(dict[str, object], root["$fields"])
    if "inventory_snapshot" in fields:
        return archive, ()
    rooms = cast(list[dict[str, object]], fields["rooms"])
    retained: list[dict[str, object]] = []
    invalidated: list[tuple[str, str]] = []
    missing: set[str] = set()
    areas: set[str] = set()
    answers: list[DerivationAnswer] = []
    for item in rooms:
        row = cast(dict[str, object], item["$fields"])
        room_id = cast(str, row["room_id"])
        area_id = row["ha_area_id"]
        if area_id is None:
            missing.add(room_id)
            invalidated.append(("room", room_id))
            continue
        if not isinstance(area_id, str) or not area_id or area_id in areas:
            raise ValueError("Beta Room archive has invalid HA area identity")
        areas.add(area_id)
        retained.append(item)
        values: dict[str, str | int] = {
            "/floor": cast(int, row["floor"]),
            "/enclosure": cast(str, row["enclosure"]),
        }
        if row["display_name"] is not None:
            values["/display_name"] = cast(str, row["display_name"])
        answers.append(DerivationAnswer(DerivationKey("ha_area", area_id), values))
    fields["rooms"] = retained
    if missing:

        def references_missing(value: object) -> bool:
            if isinstance(value, dict):
                for key, item in value.items():
                    if key == "room_id" and item in missing:
                        return True
                    if key == "other_side" and item != "outside" and item in missing:
                        return True
                    if key == "room_ids" and isinstance(item, dict):
                        if any(room_id in missing for room_id in cast(list[str], item["$set"])):
                            return True
                    if references_missing(item):
                        return True
            elif isinstance(value, list):
                return any(references_missing(item) for item in value)
            return False

        for inventory, kind, id_field in (
            ("zones", "zone", "zone_id"),
            ("openings", "opening", "opening_id"),
            ("sensors", "sensor", None),
            ("fusions", "fusion_rule", "fusion_id"),
            ("actuators", "actuator", "actuator_id"),
        ):
            kept: list[dict[str, object]] = []
            for item in cast(list[dict[str, object]], fields[inventory]):
                if not references_missing(item):
                    kept.append(item)
                    continue
                row = cast(dict[str, object], item["$fields"])
                if id_field is None:
                    sensor_input = cast(dict[str, object], row["sensor_input"])
                    read = cast(dict[str, object], sensor_input["$fields"])["read"]
                    object_id = cast(
                        str,
                        cast(dict[str, object], cast(dict[str, object], read)["$fields"])[
                            "sensor_id"
                        ],
                    )
                else:
                    object_id = cast(str, row[id_field])
                invalidated.append((kind, object_id))
            fields[inventory] = kept
        defaults = cast(dict[str, object], fields["guest_stay_defaults"])
        default_fields = cast(dict[str, object], defaults["$fields"])
        default_fields["guest_room_ids"] = [
            room_id
            for room_id in cast(list[str], default_fields["guest_room_ids"])
            if room_id not in missing
        ]
    fields["inventory_snapshot"] = project_registry_definition(
        HaInventorySnapshot(areas=tuple((area_id, None) for area_id in sorted(areas)))
    )
    fields["derivation_answers"] = [
        project_registry_definition(answer)
        for answer in sorted(answers, key=lambda answer: answer.key.source_id)
    ]
    return replace(archive, definitions_bytes=canonical_json_bytes(root)), tuple(invalidated)
