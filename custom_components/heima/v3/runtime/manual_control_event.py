"""Materialize a verified Layer-0 manual-control edge as one event fact."""

from dataclasses import dataclass
from typing import Literal

from ..contracts.fact_sources import FactSource, UserActor
from ..contracts.house_facts import HouseFact, build_house_fact
from ..contracts.instants import EvidenceInstant, validate_instant
from .actuator_staging import StagedActuatorInventory
from .event_cycle_ingress import EventCycleIngress


@dataclass(frozen=True, slots=True)
class VerifiedManualControlEdge:
    """Input from the trusted HA or core-approved physical ingress boundary.

    Construction alone grants no authority. The caller proves a changed,
    deduplicated registered channel and authenticates the origin before using
    this record. No HA user/entity/context or observed state is retained here.
    """

    actuator_id: str
    controlled_channel: str
    control_edge_id: str
    when: EvidenceInstant
    correlation_id: str
    actor_type: Literal["user", "physical"]
    user_actor: UserActor | None

    def __post_init__(self) -> None:
        for value in (
            self.actuator_id,
            self.controlled_channel,
            self.control_edge_id,
            self.correlation_id,
        ):
            if type(value) is not str or not value:
                raise ValueError("Manual-control edge requires nonempty identifiers")
        validate_instant(self.when)
        if self.actor_type not in ("user", "physical"):
            raise ValueError("Manual-control edge needs verified user or physical origin")
        if (self.actor_type == "user") != (type(self.user_actor) is UserActor):
            raise ValueError("UserActor is required exactly for authenticated control")
        if self.user_actor is not None:
            self.user_actor.__post_init__()


class ManualControlEventProducer:
    """Producer-owned edge-id deduplication before exact event admission.

    The trusted ingress supplies only verified edges. Duplicate retries reuse
    the first event, while one edge id with conflicting content is a contract
    violation. The producer never accepts a caller-supplied FactSource.
    """

    def __init__(self, actuators: StagedActuatorInventory, ingress: EventCycleIngress) -> None:
        if type(actuators) is not StagedActuatorInventory:
            raise TypeError("Manual control needs staged Actuators")
        if type(ingress) is not EventCycleIngress:
            raise TypeError("Manual control needs exact cycle event ingress")
        self._actuators = actuators
        self._ingress = ingress
        self._seen: dict[str, HouseFact] = {}

    def emit_verified(self, edge: VerifiedManualControlEdge) -> bool:
        """Return False for an identical retry or an undeclared event stream."""
        self._ingress.require_active()
        if type(edge) is not VerifiedManualControlEdge:
            raise TypeError("Manual control needs a verified edge record")
        edge.__post_init__()
        actuator = self._actuators.by_id.get(edge.actuator_id)
        if actuator is None or not any(
            channel.controlled_channel == edge.controlled_channel for channel in actuator.channels
        ):
            raise ValueError("Manual-control edge has no registered Actuator channel")
        source = FactSource(
            "user_response",
            edge.actuator_id,
            "actuator_control",
            actor_type=edge.actor_type,
            correlation_id=edge.correlation_id,
            user_actor=edge.user_actor,
        )
        fact = build_house_fact(
            fact_type="actuator.manual_control",
            value={
                "actuator_id": edge.actuator_id,
                "controlled_channel": edge.controlled_channel,
                "control_edge_id": edge.control_edge_id,
            },
            where=actuator.where,
            when=edge.when,
            source=source,
            confidence=1,
        ).fact
        previous = self._seen.get(edge.control_edge_id)
        if previous is not None:
            if fact != previous:
                raise ValueError("Manual-control edge id has conflicting event content")
            return False
        if not self._ingress.admit(fact):
            return False
        self._seen[edge.control_edge_id] = fact
        return True
