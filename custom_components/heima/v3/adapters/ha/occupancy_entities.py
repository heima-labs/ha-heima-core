"""Committed room and house occupancy feed for the HA binary-sensor platform."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from ...contracts.fact_state import FactIdentityKey, state_identity_key
from ...contracts.house_facts import HouseFact
from ...contracts.location import Location
from ...runtime.change_set_preview import ChangeSetPreview
from ...runtime.committed_state_observers import (
    CommittedStateChange,
    CommittedStateDeclaration,
    CommittedStateObservers,
    CommittedStateSubscription,
)


@dataclass(frozen=True, slots=True)
class OccupancyEntityDefinition:
    unique_id: str
    fact_key: FactIdentityKey
    room_id: str | None
    ha_area_id: str | None
    display_name: str | None


class OccupancyEntityFeed:
    """Only committed observer changes update fact-backed entity state."""

    def __init__(self) -> None:
        self.definitions: dict[str, OccupancyEntityDefinition] = {}
        self.facts: dict[str, HouseFact | None] = {}
        self._catalog_listeners: set[Callable[[], None]] = set()
        self._fact_listeners: set[Callable[[str], None]] = set()

    def listen_catalog(self, callback: Callable[[], None]) -> Callable[[], None]:
        self._catalog_listeners.add(callback)
        callback()
        return lambda: self._catalog_listeners.discard(callback)

    def listen_fact(self, callback: Callable[[str], None]) -> Callable[[], None]:
        self._fact_listeners.add(callback)
        return lambda: self._fact_listeners.discard(callback)

    def clear(self) -> None:
        self.definitions = {}
        self.facts = {}
        for callback in tuple(self._catalog_listeners):
            callback()

    def activate(
        self,
        preview: ChangeSetPreview,
        observers: CommittedStateObservers,
        companions: Iterable[CommittedStateDeclaration] = (),
    ) -> None:
        """Redeclare exact keys, with other Layer-8 observers, at the generation boundary."""
        room_claims = {
            claim.where.room_id: claim.where
            for claim in preview.semantic.state_claims
            if claim.fact_type == "occupancy" and claim.where.scope == "room"
        }
        definitions: dict[str, OccupancyEntityDefinition] = {}
        for room_id, where in room_claims.items():
            if room_id is None:
                continue
            room = preview.registry.rooms.by_id[room_id]
            unique_id = "heima_v3_occupancy_room_" + room_id
            definitions[unique_id] = OccupancyEntityDefinition(
                unique_id,
                state_identity_key("occupancy", where),
                room_id,
                room.ha_area_id,
                room.display_name,
            )
        if any(
            claim.fact_type == "occupancy" and claim.where.scope == "casa"
            for claim in preview.semantic.state_claims
        ):
            unique_id = "heima_v3_occupancy_casa"
            definitions[unique_id] = OccupancyEntityDefinition(
                unique_id,
                state_identity_key("occupancy", Location("casa")),
                None,
                None,
                None,
            )
        removed = self.definitions.keys() - definitions.keys()
        for unique_id in removed:
            self.facts.pop(unique_id, None)
        self.definitions = definitions

        def notify(unique_id: str) -> Callable[[CommittedStateChange], None]:
            return lambda change: self._on_change(unique_id, change)

        observers.redeclare(
            (
                *(
                    (
                        CommittedStateSubscription("layer8." + unique_id, definition.fact_key),
                        notify(unique_id),
                    )
                    for unique_id, definition in definitions.items()
                ),
                *companions,
            )
        )
        for callback in tuple(self._catalog_listeners):
            callback()

    def _on_change(self, unique_id: str, change: CommittedStateChange) -> None:
        if unique_id not in self.definitions:
            return
        self.facts[unique_id] = change.fact
        for callback in tuple(self._fact_listeners):
            callback(unique_id)
