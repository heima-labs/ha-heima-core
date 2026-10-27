"""Admit exact Actuator channel projections in an active Layer-0/1 cycle."""

import json

from .actuator_channel_state_claims import actuator_channel_state_claims
from .actuator_channel_state_projection import ChannelStateProjection, ChannelStateProjector
from .actuator_observation_edge import (
    CanonicalChannelObservation,
    NormalizedActuatorObservationEdge,
)
from .actuator_staging import StagedActuatorInventory
from .cycle_runner import CycleLease
from .producer_staging import StaticStateClaim
from .state_acceptance import AcceptedStateTransition, StateAcceptanceCoordinator
from .state_producers import (
    ActiveStateGeneration,
    FixedSourceStateProducer,
    PreparedStateProducerGeneration,
)


class ChannelStateAdmission:
    """Join a bounded projector to generation-fenced fixed state producers.

    Every returned transition must be forwarded by the cycle owner before
    another admission. A manual-origin join id does not itself emit the
    separately verified event or guarantee a durable atomic pair.
    """

    def __init__(
        self,
        actuators: StagedActuatorInventory,
        generation: PreparedStateProducerGeneration,
        read_active: ActiveStateGeneration,
        coordinator: StateAcceptanceCoordinator,
    ) -> None:
        if type(generation) is not PreparedStateProducerGeneration:
            raise TypeError("Channel admission needs a prepared state generation")
        if type(coordinator) is not StateAcceptanceCoordinator:
            raise TypeError("Channel admission needs a state coordinator")
        if not callable(read_active):
            raise TypeError("Channel admission needs an active generation reader")
        projector = ChannelStateProjector(actuators)
        ports: dict[StaticStateClaim, FixedSourceStateProducer] = {}
        for claim in actuator_channel_state_claims(actuators):
            ports[claim] = generation.bind(claim, read_active)
        self._projector = projector
        self._ports = ports
        self._generation = generation
        self._coordinator = coordinator

    def _active(self, lease: CycleLease) -> None:
        if type(lease) is not CycleLease:
            raise TypeError("Channel admission needs a cycle lease")
        self._coordinator.require_current_cycle(lease.state)
        if lease.state.generation is not self._generation:
            raise ValueError("Channel admission belongs to another generation")

    def _admit(
        self, lease: CycleLease, projection: ChannelStateProjection
    ) -> AcceptedStateTransition | None:
        port = self._ports[projection.claim]
        value = None if projection.value is None else json.loads(projection.value.canonical_bytes)
        return self._coordinator.accept(
            lease.state,
            port,
            value=value,
            confidence=1 if projection.available else None,
            available=projection.available,
            when=projection.when,
        )

    def initial(
        self, lease: CycleLease, observation: CanonicalChannelObservation
    ) -> AcceptedStateTransition | None:
        """Admit the current-cycle initial/recovery assertion at the barrier."""
        self._active(lease)
        projection = self._projector.initial(observation, barrier_when=lease.tick.when)
        return self._admit(lease, projection)

    def changed(
        self, lease: CycleLease, edge: NormalizedActuatorObservationEdge
    ) -> AcceptedStateTransition | None:
        """Admit an actual changed edge at its assigned ingress instant."""
        self._active(lease)
        return self._admit(lease, self._projector.changed(edge))

    def unavailable(
        self, lease: CycleLease, actuator_id: str, controlled_channel: str
    ) -> AcceptedStateTransition | None:
        """Admit absence at the cycle barrier without fabricating an edge."""
        self._active(lease)
        return self._admit(
            lease,
            self._projector.unavailable(actuator_id, controlled_channel, when=lease.tick.when),
        )
