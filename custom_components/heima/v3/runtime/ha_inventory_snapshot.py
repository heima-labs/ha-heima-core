"""Stored HA inventory input and administrator answers for Layer-2 derivation."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal


@dataclass(frozen=True, slots=True)
class HaEntityRecord:
    entity_id: str
    device_id: str | None
    area_id: str | None
    domain: str
    disabled: bool
    hidden: bool
    entity_category: Literal["config", "diagnostic"] | None
    device_class: str | None
    state_class: str | None
    unit_of_measurement: str | None
    is_group: bool | None


@dataclass(frozen=True, slots=True)
class HaInventorySnapshot:
    areas: tuple[tuple[str, str | None], ...] = ()
    floors: tuple[tuple[str, int | None], ...] = ()
    devices: tuple[tuple[str, str | None], ...] = ()
    entities: tuple[HaEntityRecord, ...] = ()
    persons: tuple[tuple[str, str | None], ...] = ()


@dataclass(frozen=True, slots=True)
class DerivationKey:
    source: str
    source_id: str


DERIVATION_SOURCES = frozenset(
    {
        "ha_area",
        "ha_label",
        "floor",
        "discovery_entity",
        "actuator_entity",
        "producer_requirement",
        "ha_person",
        "ha_person_recipient",
        "consent_authority",
        "goal_preset",
    }
)


@dataclass(frozen=True, slots=True)
class DerivationAnswer:
    key: DerivationKey
    values: Mapping[str, str | int | None] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class DerivationExclusion:
    key: DerivationKey


@dataclass(frozen=True, slots=True)
class ReconciliationHold:
    object_kind: str
    object_id: str
    held_definition: dict[str, object] | None
    cause: Literal["staging_error", "impact"]
    consumers: tuple[tuple[str, str], ...]
