"""Decode the stored Layer-2 HA inventory and Room derivation answers."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import cast

from ..runtime.ha_inventory_snapshot import (
    DERIVATION_SOURCES,
    DerivationAnswer,
    DerivationExclusion,
    DerivationKey,
    HaEntityRecord,
    HaInventorySnapshot,
    ReconciliationHold,
)
from ..runtime.layer2_definition_json import decode_layer2_definition
from ..runtime.room_staging import Room
from .layer2_definition_archive import Layer2DefinitionArchive
from .read_composed_generation import _decode


@dataclass(frozen=True, slots=True)
class DecodedInventory:
    snapshot: HaInventorySnapshot
    answers: tuple[DerivationAnswer, ...]
    legacy: bool
    holds: tuple[ReconciliationHold, ...] = ()
    exclusions: tuple[DerivationExclusion, ...] = ()


def _record(value: object, cls: type[object], names: frozenset[str]) -> dict[str, object]:
    if type(value) is not dict or value.keys() != {"$type", "$fields"}:
        raise ValueError("Inventory archive item needs a tagged record")
    if value["$type"] != f"{cls.__module__}.{cls.__qualname__}":
        raise ValueError("Inventory archive item has an unknown type")
    fields = value["$fields"]
    if type(fields) is not dict or fields.keys() != names:
        raise ValueError("Inventory archive item has an unknown field set")
    return cast(dict[str, object], fields)


def _pairs(
    value: object, label: str, second: Callable[[object], bool]
) -> tuple[tuple[str, object], ...]:
    if type(value) is not list:
        raise ValueError(f"Inventory {label} needs an array")
    pairs: list[tuple[str, object]] = []
    for pair in value:
        if (
            type(pair) is not list
            or len(pair) != 2
            or type(pair[0]) is not str
            or not pair[0]
            or not second(pair[1])
        ):
            raise ValueError(f"Inventory {label} has an invalid pair")
        pairs.append((pair[0], pair[1]))
    keys = [key for key, _ in pairs]
    if keys != sorted(set(keys)):
        raise ValueError(f"Inventory {label} needs canonical unique order")
    return tuple(pairs)


def decode_layer2_inventory(archive: Layer2DefinitionArchive) -> DecodedInventory:
    root = _decode(archive.definitions_bytes)
    if type(root) is not dict or type(root.get("$fields")) is not dict:
        raise ValueError("Inventory archive needs definition fields")
    fields = root["$fields"]
    raw_snapshot = fields.get("inventory_snapshot")
    if raw_snapshot is None:
        return DecodedInventory(HaInventorySnapshot(), (), True)
    row = _record(
        raw_snapshot,
        HaInventorySnapshot,
        frozenset({"areas", "floors", "devices", "entities", "persons"}),
    )

    def nullable_text(item: object) -> bool:
        return item is None or type(item) is str

    areas = _pairs(row["areas"], "areas", nullable_text)
    floors = _pairs(row["floors"], "floors", lambda item: item is None or type(item) is int)
    devices = _pairs(row["devices"], "devices", nullable_text)
    persons = _pairs(row["persons"], "persons", nullable_text)
    raw_entities = row["entities"]
    if type(raw_entities) is not list:
        raise ValueError("Inventory entities need an array")
    entities: list[HaEntityRecord] = []
    for item in raw_entities:
        entity = _record(
            item,
            HaEntityRecord,
            frozenset(
                {
                    "entity_id",
                    "device_id",
                    "area_id",
                    "domain",
                    "disabled",
                    "hidden",
                    "entity_category",
                    "device_class",
                    "state_class",
                    "unit_of_measurement",
                    "is_group",
                }
            ),
        )
        if (
            type(entity["entity_id"]) is not str
            or not entity["entity_id"]
            or type(entity["domain"]) is not str
            or type(entity["disabled"]) is not bool
            or type(entity["hidden"]) is not bool
            or entity["entity_category"] not in (None, "config", "diagnostic")
            or not all(
                nullable_text(entity[name])
                for name in (
                    "device_id",
                    "area_id",
                    "device_class",
                    "state_class",
                    "unit_of_measurement",
                )
            )
            or entity["is_group"] is not None
            and type(entity["is_group"]) is not bool
        ):
            raise ValueError("Inventory entity has invalid fields")
        entities.append(
            HaEntityRecord(
                entity["entity_id"],
                cast(str | None, entity["device_id"]),
                cast(str | None, entity["area_id"]),
                entity["domain"],
                entity["disabled"],
                entity["hidden"],
                entity["entity_category"],
                cast(str | None, entity["device_class"]),
                cast(str | None, entity["state_class"]),
                cast(str | None, entity["unit_of_measurement"]),
                entity["is_group"],
            )
        )
    if [entity.entity_id for entity in entities] != sorted(
        {entity.entity_id for entity in entities}
    ):
        raise ValueError("Inventory entities need canonical unique order")
    snapshot = HaInventorySnapshot(
        cast(tuple[tuple[str, str | None], ...], areas),
        cast(tuple[tuple[str, int | None], ...], floors),
        cast(tuple[tuple[str, str | None], ...], devices),
        tuple(entities),
        cast(tuple[tuple[str, str | None], ...], persons),
    )
    raw_answers = fields.get("derivation_answers", [])
    if type(raw_answers) is not list:
        raise ValueError("Derivation answers need an array")
    answers: list[DerivationAnswer] = []
    for item in raw_answers:
        answer = _record(item, DerivationAnswer, frozenset({"key", "values"}))
        key = _record(answer["key"], DerivationKey, frozenset({"source", "source_id"}))
        if key["source"] != "ha_area" or type(key["source_id"]) is not str:
            raise ValueError("Unknown Room derivation key")
        values = answer["values"]
        if type(values) is not dict or values.keys() != {"$map"}:
            raise ValueError("Derivation answer values need a tagged map")
        pairs = _pairs(values["$map"], "answer values", lambda _: True)
        if any(pointer not in ("/display_name", "/floor", "/enclosure") for pointer, _ in pairs):
            raise ValueError("Unknown Room answer pointer")
        answers.append(
            DerivationAnswer(
                DerivationKey("ha_area", key["source_id"]),
                cast(dict[str, str | int | None], dict(pairs)),
            )
        )
    if [answer.key.source_id for answer in answers] != sorted(
        {answer.key.source_id for answer in answers}
    ):
        raise ValueError("Room answers need canonical unique order")
    return DecodedInventory(
        snapshot,
        tuple(answers),
        False,
        _decode_reconciliation_holds(fields),
        _decode_derivation_exclusions(fields),
    )


def _decode_derivation_exclusions(
    fields: dict[str, object],
) -> tuple[DerivationExclusion, ...]:
    raw_exclusions = fields.get("derivation_exclusions", [])
    if not isinstance(raw_exclusions, list):
        raise ValueError("Derivation exclusions need an array")
    exclusions: list[DerivationExclusion] = []
    for item in raw_exclusions:
        exclusion = _record(item, DerivationExclusion, frozenset({"key"}))
        key = _record(exclusion["key"], DerivationKey, frozenset({"source", "source_id"}))
        if (
            not isinstance(key["source"], str)
            or key["source"] not in DERIVATION_SOURCES
            or not isinstance(key["source_id"], str)
            or not key["source_id"]
        ):
            raise ValueError("Unknown derivation exclusion key")
        exclusions.append(DerivationExclusion(DerivationKey(key["source"], key["source_id"])))
    keys = [(item.key.source, item.key.source_id) for item in exclusions]
    if keys != sorted(set(keys)):
        raise ValueError("Derivation exclusions need canonical unique order")
    return tuple(exclusions)


def _decode_reconciliation_holds(
    fields: dict[str, object],
) -> tuple[ReconciliationHold, ...]:
    """Decode the optional, canonically ordered Room hold archive field."""
    raw_holds = fields.get("reconciliation_holds", [])
    if type(raw_holds) is not list:
        raise ValueError("Reconciliation holds need an array")
    holds: list[ReconciliationHold] = []
    for item in raw_holds:
        hold = _record(
            item,
            ReconciliationHold,
            frozenset({"object_kind", "object_id", "held_definition", "cause", "consumers"}),
        )
        if hold["object_kind"] != "room":
            raise ValueError("Unknown reconciliation hold")
        if not isinstance(hold["object_id"], str):
            raise ValueError("Unknown reconciliation hold")
        if not hold["object_id"]:
            raise ValueError("Unknown reconciliation hold")
        if hold["cause"] != "staging_error":
            raise ValueError("Unknown reconciliation hold")
        if hold["consumers"] != []:
            raise ValueError("Unknown reconciliation hold")
        definition = hold["held_definition"]
        if definition is not None:
            if type(definition) is not dict:
                raise ValueError("Held Room needs a tagged definition")
            if definition.keys() != {"$map"}:
                raise ValueError("Held Room needs a tagged definition")
            definition = dict(_pairs(definition["$map"], "held definition", lambda _: True))
            room = cast(Room, decode_layer2_definition("room", definition))
            if room.room_id != hold["object_id"]:
                raise ValueError("Held Room id differs from hold")
        holds.append(
            ReconciliationHold(
                "room",
                hold["object_id"],
                definition,
                "staging_error",
                (),
            )
        )
    if [hold.object_id for hold in holds] != sorted({hold.object_id for hold in holds}):
        raise ValueError("Reconciliation holds need canonical unique order")
    return tuple(holds)
