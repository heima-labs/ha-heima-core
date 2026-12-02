"""Closed system.health kind and its audit fact adapter."""

from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_sources import FactSource
from ..contracts.house_facts import HouseFact, build_house_fact
from ..contracts.instants import EvidenceInstant
from ..contracts.location import Location
from ..contracts.operational_event import EventSeverity, OperationalEventValue
from ..contracts.runtime_health import RuntimeHealthOccurrence


@dataclass(frozen=True, slots=True)
class NotificationKindDescriptor:
    notification_kind: str
    claim_owner_id: str
    input_type: str
    audiences: frozenset[str]
    default_family: str
    severity: EventSeverity
    delivered_phases: frozenset[str]
    clearing_phases: frozenset[str]
    response_owner_id: str | None
    context_versions: frozenset[int]
    core_adapter: Callable[[RuntimeHealthOccurrence, EvidenceInstant | None], HouseFact]


def _system_health_core_adapter(
    occurrence: RuntimeHealthOccurrence, when: EvidenceInstant | None
) -> HouseFact:
    return system_health_fact(occurrence, when=when)


SYSTEM_HEALTH = NotificationKindDescriptor(
    "system.health",
    "layer6.system_health",
    "RuntimeHealthOccurrence",
    frozenset({"administrators"}),
    "attention",
    "error",
    frozenset({"error_opened", "restored"}),
    frozenset(),
    None,
    frozenset({1}),
    _system_health_core_adapter,
)
NOTIFICATION_KINDS = MappingProxyType({SYSTEM_HEALTH.notification_kind: SYSTEM_HEALTH})


def notification_item_address(kind: str) -> str:
    if kind == SYSTEM_HEALTH.notification_kind:
        return "/heima/system/health"
    raise ValueError(f"Unknown notification kind {kind}")


def notification_item_tag(kind: str) -> str:
    if kind == SYSTEM_HEALTH.notification_kind:
        return "heima:system.health:" + sha256(canonical_json_bytes([])).hexdigest()[:32]
    raise ValueError(f"Unknown notification kind {kind}")


SYSTEM_HEALTH_TAG = notification_item_tag(SYSTEM_HEALTH.notification_kind)


def system_health_fact(
    occurrence: RuntimeHealthOccurrence, *, when: EvidenceInstant | None = None
) -> HouseFact:
    RuntimeHealthOccurrence.__post_init__(occurrence)
    value = OperationalEventValue(
        "system.health:" + occurrence.operation_id,
        SYSTEM_HEALTH.severity,
        1,
        {
            "operation_id": occurrence.operation_id,
            "transition_sequence": occurrence.transition_sequence,
            "phase": occurrence.phase,
            "causes": canonical_json_bytes(occurrence.causes).decode("utf-8"),
        },
    )
    return build_house_fact(
        fact_type=SYSTEM_HEALTH.notification_kind,
        value=value,
        where=Location("casa"),
        when=occurrence.detected_at if when is None else when,
        source=FactSource(
            "system", SYSTEM_HEALTH.claim_owner_id, correlation_id=occurrence.operation_id
        ),
        confidence=1,
    ).fact
