"""Link a normalized physical change to its verified manual-control event."""

from typing import Literal

from ..contracts.fact_sources import UserActor
from ..contracts.instants import validate_instant
from .actuator_observation_edge import (
    NormalizedActuatorObservationEdge,
    VerifiedObservationOrigin,
)
from .manual_control_event import ManualControlEventProducer, VerifiedManualControlEdge


def emit_manual_control_from_observation(
    edge: NormalizedActuatorObservationEdge,
    *,
    user_actor: UserActor | None,
    correlation_id: str,
    producer: ManualControlEventProducer,
) -> bool:
    """Emit only a manual origin; False means a nonmanual physical edge.

    The trusted ingress already verified the origin proof and minted the edge.
    This bridge cross-checks its closed class and preserves the exact edge id
    and instant. It grants no HA command or physical-adapter authority.
    """
    if type(edge) is not NormalizedActuatorObservationEdge:
        raise TypeError("Manual-control bridge needs a normalized observation edge")
    if type(producer) is not ManualControlEventProducer:
        raise TypeError("Manual-control bridge needs its cycle producer")
    if type(correlation_id) is not str or not correlation_id:
        raise ValueError("Manual-control bridge needs a correlation id")
    if type(edge.edge_id) is not str or not edge.edge_id:
        raise ValueError("Normalized manual edge needs a nonempty id")
    validate_instant(edge.when)
    VerifiedObservationOrigin(edge.origin, edge.origin_proof)
    if edge.origin != "manual":
        return False
    if not edge.changed_facets:
        raise ValueError("Manual-control event requires a physical facet change")
    actor_type: Literal["user", "physical"]
    if edge.origin_proof == "direct_authenticated_command":
        if type(user_actor) is not UserActor:
            raise ValueError("Direct manual control requires authenticated UserActor")
        actor_type = "user"
    else:
        if user_actor is not None:
            raise ValueError("Physical manual control cannot carry a UserActor")
        actor_type = "physical"
    verified = VerifiedManualControlEdge(
        edge.actuator_id,
        edge.controlled_channel,
        edge.edge_id,
        edge.when,
        correlation_id,
        actor_type,
        user_actor,
    )
    return producer.emit_verified(verified)
