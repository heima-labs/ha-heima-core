"""Committed casa facts behind the Layer-8 house avatar (§5.5, CA4-189)."""

from collections.abc import Callable

from ...contracts.fact_state import state_identity_key
from ...contracts.house_facts import HouseFact
from ...contracts.location import Location
from ...runtime.committed_state_observers import (
    CommittedStateChange,
    CommittedStateDeclaration,
    CommittedStateSubscription,
)
from ...runtime.house_avatar import AVATAR_FACT_TYPES


class HouseAvatarFeed:
    """Only committed observer changes update the facts the avatar reads."""

    def __init__(self) -> None:
        self.facts: dict[str, HouseFact | None] = {}

    def declarations(self) -> tuple[CommittedStateDeclaration, ...]:
        """Fixed casa keys, redeclared with the other Layer-8 observers at each swap."""

        def notify(fact_type: str) -> Callable[[CommittedStateChange], None]:
            return lambda change: self.facts.__setitem__(fact_type, change.fact)

        return tuple(
            (
                CommittedStateSubscription(
                    "layer8.house_avatar." + fact_type,
                    state_identity_key(fact_type, Location("casa")),
                ),
                notify(fact_type),
            )
            for fact_type in AVATAR_FACT_TYPES
        )

    def clear(self) -> None:
        self.facts = {}
