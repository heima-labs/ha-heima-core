"""Decode one canonical queued fact with an explicit owner-supplied value codec."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_sources import (
    FactSource,
    FactSourceActorType,
    FactSourceKind,
    HouseholdRole,
    UserActor,
)
from ..contracts.fact_state import FactIdentityKey, state_identity_key
from ..contracts.house_facts import HouseFact, build_house_fact
from ..contracts.instants import validate_instant
from ..contracts.location import Location, ScopeKind
from ..runtime.retry_queue_policy import queued_fact_bytes
from ..runtime.state_acceptance import AppendOrder

type FactValueDecoder = Callable[[str, object], object]


@dataclass(frozen=True, slots=True)
class DecodedQueuedFact:
    fact: HouseFact
    order: AppendOrder


@dataclass(frozen=True, slots=True)
class LatestStateHeader:
    """Only the identity, availability and source needed for bootstrap reconciliation."""

    key: FactIdentityKey
    available: bool
    source: FactSource


def decode_latest_state_header(encoded: bytes) -> LatestStateHeader:
    """Project a canonical persisted state without decoding its historical value."""
    if type(encoded) is not bytes:
        raise TypeError("Persisted state requires bytes")
    decoded = json.loads(encoded, object_pairs_hook=_unique_object)
    if canonical_json_bytes(decoded) != encoded:
        raise ValueError("Persisted state is not canonical JSON")
    envelope = _fields(decoded, {"fact", "order"}, "envelope")
    order_fields = _fields(envelope["order"], {"cycle_id", "ordinal"}, "order")
    AppendOrder(_integer(order_fields["cycle_id"]), _integer(order_fields["ordinal"]))
    fact = _fields(envelope["fact"], {"fact_type", "value", "where", "when", "how"}, "fact")
    where = _fields(fact["where"], {"scope", "room_id", "zone_id", "room_ids"}, "Location")
    room_ids = where["room_ids"]
    if room_ids is not None:
        if type(room_ids) is not list:
            raise TypeError("Persisted room set must be an array")
        room_ids = frozenset(_string(item) for item in room_ids)
    location = Location(
        cast(ScopeKind, _string(where["scope"])),
        _optional_string(where["room_id"]),
        _optional_string(where["zone_id"]),
        room_ids,
    )
    validate_instant(fact["when"])
    how = _fields(fact["how"], {"confidence", "source", "available", "evidence"}, "provenance")
    source_fields = _fields(
        how["source"],
        {
            "kind",
            "source_id",
            "source_type",
            "configuration_fingerprint",
            "route_fingerprint",
            "actor_type",
            "correlation_id",
            "user_actor",
        },
        "source",
    )
    actor_fields = source_fields["user_actor"]
    actor = None
    if actor_fields is not None:
        actor_value = _fields(actor_fields, {"household_role", "ha_admin"}, "user actor")
        actor = UserActor(
            cast(HouseholdRole, _string(actor_value["household_role"])),
            _boolean(actor_value["ha_admin"]),
        )
    source = FactSource(
        cast(FactSourceKind, _string(source_fields["kind"])),
        _string(source_fields["source_id"]),
        _optional_string(source_fields["source_type"]),
        _optional_string(source_fields["configuration_fingerprint"]),
        _optional_string(source_fields["route_fingerprint"]),
        cast(FactSourceActorType, _string(source_fields["actor_type"])),
        _string(source_fields["correlation_id"]),
        actor,
    )
    return LatestStateHeader(
        state_identity_key(_string(fact["fact_type"]), location),
        _boolean(how["available"]),
        source,
    )


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Persisted fact has a duplicate JSON key")
        result[key] = value
    return result


def _fields(value: object, expected: set[str], label: str) -> dict[str, object]:
    if type(value) is not dict or set(value) != expected:
        raise ValueError(f"Persisted {label} has the wrong fields")
    return value


def _string(value: object) -> str:
    if type(value) is not str:
        raise TypeError("Persisted fact field must be text")
    return value


def _optional_string(value: object) -> str | None:
    return None if value is None else _string(value)


def _integer(value: object) -> int:
    if type(value) is not int:
        raise TypeError("Persisted append position must be an integer")
    return value


def _boolean(value: object) -> bool:
    if type(value) is not bool:
        raise TypeError("Persisted fact flag must be boolean")
    return value


def decode_queued_fact(
    encoded: bytes,
    *,
    value_decoder: FactValueDecoder,
    test_mode: bool = False,
) -> DecodedQueuedFact:
    """Rebuild a validated fact and original append order from exact bytes.

    The staged producer/consumer registry must supply the value decoder for
    this fact type. It reconstructs any named frozen dataclass value; this
    boundary never silently turns such a value into an ordinary mapping.
    Re-encoding rejects a codec that changes the stored canonical value.
    """
    if type(encoded) is not bytes:
        raise TypeError("Persisted fact requires bytes")
    if not callable(value_decoder):
        raise TypeError("Persisted fact requires a value decoder")
    if type(test_mode) is not bool:
        raise TypeError("Persisted fact test mode requires a boolean")
    decoded = json.loads(encoded, object_pairs_hook=_unique_object)
    if canonical_json_bytes(decoded) != encoded:
        raise ValueError("Persisted fact is not canonical JSON")
    envelope = _fields(decoded, {"fact", "order"}, "envelope")
    order_fields = _fields(envelope["order"], {"cycle_id", "ordinal"}, "order")
    order = AppendOrder(_integer(order_fields["cycle_id"]), _integer(order_fields["ordinal"]))
    fact_fields = _fields(envelope["fact"], {"fact_type", "value", "where", "when", "how"}, "fact")
    where = _fields(fact_fields["where"], {"scope", "room_id", "zone_id", "room_ids"}, "Location")
    room_ids = where["room_ids"]
    if room_ids is not None:
        if type(room_ids) is not list:
            raise TypeError("Persisted room set must be an array")
        room_ids = frozenset(_string(item) for item in room_ids)
    location = Location(
        cast(ScopeKind, _string(where["scope"])),
        _optional_string(where["room_id"]),
        _optional_string(where["zone_id"]),
        room_ids,
    )
    how = _fields(
        fact_fields["how"], {"confidence", "source", "available", "evidence"}, "provenance"
    )
    source_fields = _fields(
        how["source"],
        {
            "kind",
            "source_id",
            "source_type",
            "configuration_fingerprint",
            "route_fingerprint",
            "actor_type",
            "correlation_id",
            "user_actor",
        },
        "source",
    )
    actor_fields = source_fields["user_actor"]
    actor = None
    if actor_fields is not None:
        actor_value = _fields(actor_fields, {"household_role", "ha_admin"}, "user actor")
        actor = UserActor(
            cast(HouseholdRole, _string(actor_value["household_role"])),
            _boolean(actor_value["ha_admin"]),
        )
    source = FactSource(
        cast(FactSourceKind, _string(source_fields["kind"])),
        _string(source_fields["source_id"]),
        _optional_string(source_fields["source_type"]),
        _optional_string(source_fields["configuration_fingerprint"]),
        _optional_string(source_fields["route_fingerprint"]),
        cast(FactSourceActorType, _string(source_fields["actor_type"])),
        _string(source_fields["correlation_id"]),
        actor,
    )
    fact_type = _string(fact_fields["fact_type"])
    value = value_decoder(fact_type, fact_fields["value"])
    built = build_house_fact(
        fact_type=fact_type,
        value=value,
        where=location,
        when=validate_instant(fact_fields["when"]),
        source=source,
        confidence=cast(float | None, how["confidence"]),
        available=_boolean(how["available"]),
        evidence=how["evidence"],
        test_mode=test_mode,
    )
    if built.diagnostics:
        raise ValueError("Persisted fact has invalid evidence")
    if queued_fact_bytes(built.fact, order) != encoded:
        raise ValueError("Value decoder changed the persisted fact")
    return DecodedQueuedFact(built.fact, order)
