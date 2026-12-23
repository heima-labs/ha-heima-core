"""Closed system.health kind and its audit fact adapter."""

from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.configuration_reconciliation import ConfigurationReconciliationOccurrence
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
    core_adapter: Callable[
        [RuntimeHealthOccurrence | ConfigurationReconciliationOccurrence, EvidenceInstant | None],
        HouseFact,
    ]
    item_tag: Callable[[HouseFact | None], str]
    item_address: Callable[[HouseFact | None], str]
    tag_without_fact: bool


def _health_tag(_fact: HouseFact | None) -> str:
    return "heima:system.health:" + sha256(canonical_json_bytes([])).hexdigest()[:32]


def _health_address(_fact: HouseFact | None) -> str:
    return "/heima/system/health"


def _reconciliation_tag(fact: HouseFact | None) -> str:
    assert fact is not None
    value = cast(OperationalEventValue, fact.value)
    return (
        "heima:configuration.reconciled:"
        + sha256(canonical_json_bytes([value.notification_key])).hexdigest()[:32]
    )


def _reconciliation_address(fact: HouseFact | None) -> str:
    assert fact is not None
    value = cast(OperationalEventValue, fact.value)
    return "/heima/system/history/" + str(value.context["composed_generation_id"])


def _system_health_core_adapter(
    occurrence: RuntimeHealthOccurrence | ConfigurationReconciliationOccurrence,
    when: EvidenceInstant | None,
) -> HouseFact:
    return system_health_fact(cast(RuntimeHealthOccurrence, occurrence), when=when)


def reconciliation_phase(occurrence: ConfigurationReconciliationOccurrence) -> str:
    """An all-release commit is audit only."""
    return (
        "committed"
        if any(change.change != "released" for change in occurrence.changes)
        else "holds_released"
    )


def _reconciliation_core_adapter(
    occurrence: RuntimeHealthOccurrence | ConfigurationReconciliationOccurrence,
    when: EvidenceInstant | None,
) -> HouseFact:
    occurrence = cast(ConfigurationReconciliationOccurrence, occurrence)
    ConfigurationReconciliationOccurrence.__post_init__(occurrence)
    value = OperationalEventValue(
        "configuration.reconciled:" + occurrence.operation_id,
        "info",
        1,
        {
            "operation_id": occurrence.operation_id,
            "composed_generation_id": occurrence.composed_generation_id,
            "changes": canonical_json_bytes(occurrence.changes).decode("utf-8"),
            "phase": reconciliation_phase(occurrence),
        },
    )
    return build_house_fact(
        fact_type="configuration.reconciled",
        value=value,
        where=Location("casa"),
        when=occurrence.effective_at if when is None else when,
        source=FactSource(
            "system", "layer6.configuration_reconciliation", correlation_id=occurrence.operation_id
        ),
        confidence=1,
    ).fact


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
    _health_tag,
    _health_address,
    True,
)
CONFIGURATION_RECONCILED = NotificationKindDescriptor(
    "configuration.reconciled",
    "layer6.configuration_reconciliation",
    "ConfigurationReconciliationOccurrence",
    frozenset({"administrators"}),
    "governance",
    "info",
    frozenset({"committed"}),
    frozenset(),
    None,
    frozenset({1}),
    _reconciliation_core_adapter,
    _reconciliation_tag,
    _reconciliation_address,
    False,
)
NOTIFICATION_KINDS = MappingProxyType(
    {
        SYSTEM_HEALTH.notification_kind: SYSTEM_HEALTH,
        CONFIGURATION_RECONCILED.notification_kind: CONFIGURATION_RECONCILED,
    }
)


def notification_item_address(kind: str, fact: HouseFact | None = None) -> str:
    return NOTIFICATION_KINDS[kind].item_address(fact)


def notification_item_tag(kind: str, fact: HouseFact | None = None) -> str:
    return NOTIFICATION_KINDS[kind].item_tag(fact)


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
