"""Pure Layer 0 §5.1.1 origin decision for a registered power edge."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from ..contracts.fact_sources import UserActor
from .actuator_observation_edge import VerifiedObservationOrigin

type ActorClass = Literal["no_user", "system_user", "user"]
type Power = Literal["on", "off"]

DIRECT_WINDOW_SECONDS = 60.0
LATE_WINDOW_SECONDS = 120.0
_DIRECT_SERVICES = frozenset({"turn_on", "turn_off", "toggle"})


@dataclass(frozen=True, slots=True)
class CallFact:
    """Bounded call evidence; no HA user id or service payload survives ingress."""

    call_id: int
    context_id: str
    fired_at: float
    domain: str
    service: str
    explicit_targets: frozenset[str]
    has_parent: bool
    first_of_context: bool
    actor_class: ActorClass
    user_actor: UserActor | None
    expected_powers: Mapping[str, Power | None]
    consumed_entities: frozenset[str] = frozenset()
    heima: bool = False


@dataclass(frozen=True, slots=True)
class EdgeContext:
    has_parent: bool
    actor_class: ActorClass
    first_call: CallFact | None

    @property
    def has_calls(self) -> bool:
        return self.first_call is not None


@dataclass(frozen=True, slots=True)
class OriginDecision:
    origin: VerifiedObservationOrigin
    user_actor: UserActor | None = None
    consumed_call_id: int | None = None


_UNKNOWN = VerifiedObservationOrigin("unknown", "none")
_HEIMA = VerifiedObservationOrigin("heima", "none")
_AUTOMATION = VerifiedObservationOrigin("external_automation", "automation_execution")
_INTEGRATION = VerifiedObservationOrigin("external_integration", "integration_link")
_USER_MANUAL = VerifiedObservationOrigin("manual", "direct_authenticated_command")
_PHYSICAL = VerifiedObservationOrigin("manual", "approved_physical_control")


def _direct(call: CallFact, entity_id: str, edge_at: float) -> bool:
    elapsed = edge_at - call.fired_at
    return (
        call.first_of_context
        and call.actor_class == "user"
        and call.user_actor is not None
        and not call.has_parent
        and call.domain in ("light", "homeassistant")
        and call.service in _DIRECT_SERVICES
        and entity_id in call.explicit_targets
        and entity_id not in call.consumed_entities
        and 0 <= elapsed <= DIRECT_WINDOW_SECONDS
    )


def _call_decision(call: CallFact, entity_id: str, edge_at: float) -> OriginDecision:
    if call.heima:
        return OriginDecision(_HEIMA, consumed_call_id=call.call_id)
    if _direct(call, entity_id, edge_at):
        return OriginDecision(_USER_MANUAL, call.user_actor, call.call_id)
    if call.actor_class == "no_user" and not call.has_parent:  # D-I5-5
        return OriginDecision(_INTEGRATION, consumed_call_id=call.call_id)
    return OriginDecision(_AUTOMATION, consumed_call_id=call.call_id)


def classify_manual_origin(
    *,
    heima: bool,
    ingress_enabled: bool,
    entity_id: str,
    new_power: Power,
    edge_at: float,
    context: EdgeContext,
    pending: tuple[CallFact, ...],
) -> OriginDecision:
    """Apply the five ordered rules; return the call consumed by this edge."""
    if heima:
        return OriginDecision(_HEIMA)
    if context.first_call is not None:
        if not ingress_enabled:
            return OriginDecision(_UNKNOWN)
        return _call_decision(context.first_call, entity_id, edge_at)
    for call in pending:
        elapsed = edge_at - call.fired_at
        if 0 <= elapsed <= LATE_WINDOW_SECONDS and call.expected_powers.get(entity_id) == new_power:
            if not ingress_enabled:
                return OriginDecision(_UNKNOWN)
            return _call_decision(call, entity_id, edge_at)
    if context.has_parent:
        return OriginDecision(_AUTOMATION)
    if not ingress_enabled:
        return OriginDecision(_UNKNOWN)
    if context.actor_class == "no_user" and not pending:
        return OriginDecision(_PHYSICAL)
    return OriginDecision(_UNKNOWN)
