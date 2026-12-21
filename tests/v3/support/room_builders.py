"""Legacy fixture Rooms expressed through stored HA area input and answers."""

from collections.abc import Mapping
from dataclasses import replace

from custom_components.heima.v3.runtime.ha_inventory_snapshot import (
    DerivationAnswer,
    DerivationKey,
    HaInventorySnapshot,
)
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
    stage_registry_candidate,
)
from custom_components.heima.v3.runtime.room_staging import (
    Room,
    StagedRoomInventory,
    stage_rooms,
)


def stage_test_rooms(
    rooms: tuple[Room, ...], *, ha_area_names: Mapping[str, str] | None = None
) -> StagedRoomInventory:
    """Keep downstream fixtures explicit while Room derivation replaces authored adds."""
    del ha_area_names
    snapshot, answers = room_inputs(rooms)
    return stage_rooms(rooms, inventory=snapshot, answers=answers)


def room_inputs(
    rooms: tuple[Room, ...],
) -> tuple[HaInventorySnapshot, tuple[DerivationAnswer, ...]]:
    """Represent existing downstream Room fixtures as stored derivation inputs."""
    snapshot = HaInventorySnapshot(
        areas=tuple((area_id, None) for area_id in sorted({room.ha_area_id for room in rooms}))
    )
    answers = tuple(
        DerivationAnswer(
            DerivationKey("ha_area", room.ha_area_id),
            {
                "/display_name": room.display_name,
                "/floor": room.floor,
                "/enclosure": room.enclosure,
            },
        )
        for room in sorted(rooms, key=lambda room: room.ha_area_id)
    )
    return snapshot, answers


def stage_test_registry_candidate(
    generation_id: str,
    definitions: RegistryDefinitions,
    snapshot: RegistryHASnapshot,
    **kwargs,
):
    """Stage older downstream declarations through stored Room inputs."""
    if not definitions.inventory_snapshot.areas and definitions.rooms:
        inventory, answers = room_inputs(definitions.rooms)
        definitions = replace(definitions, inventory_snapshot=inventory, derivation_answers=answers)
    return stage_registry_candidate(generation_id, definitions, snapshot, **kwargs)
