"""Immutable Layer-2 Person classifications over one HA registry snapshot."""

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes


def _id(value: object, label: str) -> None:
    if type(value) is not str or not value:
        raise ValueError(f"{label} must be nonempty primitive text")
    canonical_json_bytes(value)


@dataclass(frozen=True, slots=True)
class Person:
    ha_person_id: str
    household_role: Literal["resident", "guest"]
    ha_user_id: str | None

    def __post_init__(self) -> None:
        _id(self.ha_person_id, "HA person id")
        if self.household_role not in ("resident", "guest") or type(self.household_role) is not str:
            raise ValueError("Person needs a resident or guest role")
        if self.ha_user_id is not None:
            _id(self.ha_user_id, "HA user id")


@dataclass(frozen=True, slots=True, init=False)
class StagedPersonInventory:
    persons: tuple[Person, ...]
    by_person_id: Mapping[str, Person]
    by_user_id: Mapping[str, Person]
    semantic_fingerprints: Mapping[str, str]

    def __init__(self) -> None:
        raise TypeError("Stage Persons against HA registry snapshots")


def stage_persons(
    persons: tuple[Person, ...],
    *,
    ha_person_ids: frozenset[str],
    ha_user_ids: frozenset[str],
) -> StagedPersonInventory:
    """Freeze classifications; HA registry ids only prove present references."""
    if type(persons) is not tuple or type(ha_person_ids) is not frozenset:
        raise TypeError("Person staging needs immutable declarations and HA snapshots")
    if type(ha_user_ids) is not frozenset:
        raise TypeError("Person staging needs an immutable HA user snapshot")
    for person_id in ha_person_ids:
        _id(person_id, "HA person snapshot id")
    for user_id in ha_user_ids:
        _id(user_id, "HA user snapshot id")
    by_person: dict[str, Person] = {}
    by_user: dict[str, Person] = {}
    fingerprints: dict[str, str] = {}
    for person in persons:
        if type(person) is not Person:
            raise TypeError("Person staging needs concrete classifications")
        person.__post_init__()
        if person.ha_person_id not in ha_person_ids:
            raise ValueError("Person is absent from the HA person registry")
        if person.ha_person_id in by_person:
            raise ValueError("Duplicate HA person classification")
        if person.ha_user_id is not None:
            if person.ha_user_id not in ha_user_ids:
                raise ValueError("Linked user is absent from the HA user registry")
            if person.ha_user_id in by_user:
                raise ValueError("Duplicate HA user link")
            by_user[person.ha_user_id] = person
        by_person[person.ha_person_id] = person
        fingerprints[person.ha_person_id] = sha256(
            canonical_json_bytes((person.ha_person_id, person.household_role, person.ha_user_id))
        ).hexdigest()
    result = object.__new__(StagedPersonInventory)
    object.__setattr__(result, "persons", persons)
    object.__setattr__(result, "by_person_id", MappingProxyType(by_person))
    object.__setattr__(result, "by_user_id", MappingProxyType(by_user))
    object.__setattr__(result, "semantic_fingerprints", MappingProxyType(fingerprints))
    return result
