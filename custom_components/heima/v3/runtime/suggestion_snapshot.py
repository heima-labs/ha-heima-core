"""Detached HA registry and state inputs for slow-path suggestions."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import cast


@dataclass(frozen=True, slots=True)
class AreaSnapshot:
    area_id: str
    name: str
    floor_id: str | None
    labels: frozenset[str]


@dataclass(frozen=True, slots=True)
class FloorSnapshot:
    floor_id: str
    name: str
    level: int | None


@dataclass(frozen=True, slots=True)
class LabelSnapshot:
    label_id: str
    name: str


@dataclass(frozen=True, slots=True)
class DeviceSnapshot:
    device_id: str
    area_id: str | None
    labels: frozenset[str]


@dataclass(frozen=True, slots=True)
class EntitySnapshot:
    entity_id: str
    domain: str
    device_class: str | None
    state_class: str | None
    unit: str | None
    device_id: str | None
    area_id: str | None
    suggestible: bool = True


@dataclass(frozen=True, slots=True)
class StateSnapshot:
    entity_id: str
    state: str
    attributes: Mapping[str, object]

    def __post_init__(self) -> None:
        object.__setattr__(self, "attributes", cast(Mapping[str, object], _freeze(self.attributes)))


def _freeze(value: object) -> object:
    if isinstance(value, Mapping):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, (tuple, list)):
        return tuple(_freeze(item) for item in value)
    if isinstance(value, (set, frozenset)):
        return frozenset(_freeze(item) for item in value)
    return value


@dataclass(frozen=True, slots=True)
class PersonSnapshot:
    person_id: str
    linked_user_id: str | None


@dataclass(frozen=True, slots=True)
class SuggestionHASnapshot:
    areas: tuple[AreaSnapshot, ...]
    floors: tuple[FloorSnapshot, ...]
    labels: tuple[LabelSnapshot, ...]
    devices: tuple[DeviceSnapshot, ...]
    entities: tuple[EntitySnapshot, ...]
    states: tuple[StateSnapshot, ...]
    persons: tuple[PersonSnapshot, ...]
