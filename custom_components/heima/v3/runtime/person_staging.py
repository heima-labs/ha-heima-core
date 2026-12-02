"""Immutable Layer-2 Person classifications over one HA registry snapshot."""

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from .staging_error import StagingFailure


def _id(value: str, label: str, path: str | None = None) -> None:
    if not value:
        raise StagingFailure("required", path, f"{label} must be nonempty primitive text")
    try:
        canonical_json_bytes(value)
    except (TypeError, ValueError) as error:
        raise StagingFailure("invalid_value", path, f"{label} is invalid") from error


@dataclass(frozen=True, slots=True)
class Person:
    ha_person_id: str
    household_role: Literal["resident", "guest"]
    ha_user_id: str | None

    def __post_init__(self) -> None:
        _id(self.ha_person_id, "HA person id", "/ha_person_id")
        if self.household_role not in ("resident", "guest"):
            raise StagingFailure(
                "invalid_value", "/household_role", "Person needs a resident or guest role"
            )
        if self.ha_user_id is not None:
            _id(self.ha_user_id, "HA user id", "/ha_user_id")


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
    bootstrap: bool = False,
) -> StagedPersonInventory:
    """Freeze classifications; HA registry ids only prove present references."""
    for person_id in ha_person_ids:
        _id(person_id, "HA person snapshot id")
    for user_id in ha_user_ids:
        _id(user_id, "HA user snapshot id")
    by_person: dict[str, Person] = {}
    by_user: dict[str, Person] = {}
    fingerprints: dict[str, str] = {}
    for person in persons:
        try:
            person.__post_init__()
        except StagingFailure as failure:
            raise failure.bind("layer2", "person", person.ha_person_id) from failure
        if not bootstrap and person.ha_person_id not in ha_person_ids:
            raise StagingFailure(
                "unknown_reference",
                "/ha_person_id",
                "Person is absent from the HA person registry",
                {"reference_kind": "ha_person"},
            ).bind("layer2", "person", person.ha_person_id)
        if person.ha_person_id in by_person:
            raise StagingFailure(
                "duplicate", "/ha_person_id", "Duplicate HA person classification"
            ).bind("layer2", "person", person.ha_person_id)
        if person.ha_user_id is not None:
            if not bootstrap and person.ha_user_id not in ha_user_ids:
                raise StagingFailure(
                    "unknown_reference",
                    "/ha_user_id",
                    "Linked user is absent from the HA user registry",
                    {"reference_kind": "ha_user"},
                ).bind("layer2", "person", person.ha_person_id)
            if person.ha_user_id in by_user:
                raise StagingFailure("duplicate", "/ha_user_id", "Duplicate HA user link").bind(
                    "layer2", "person", person.ha_person_id
                )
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
