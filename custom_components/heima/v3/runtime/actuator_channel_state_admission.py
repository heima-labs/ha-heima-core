"""Admit exact Actuator channel projections in an active Layer-0/1 cycle."""

import json
from collections.abc import Callable

from ..contracts.house_facts import HouseFact
from .actuator_channel_state_claims import actuator_channel_state_claims
from .actuator_channel_state_projection import (
    ChannelStateProjection,
    ChannelStateProjector,
)
from .actuator_observation_edge import (
    CanonicalChannelObservation,
    NormalizedActuatorObservationEdge,
)
from .actuator_staging import StagedActuatorInventory
from .cycle_runner import CycleLease
from .producer_staging import StaticStateClaim
from .state_acceptance import (
    AcceptedStateTransition,
    AppendOrder,
    StateAcceptanceCoordinator,
)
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
        self._coordinator.require_current_cycle(lease.state)
        if lease.state.generation is not self._generation:
            raise ValueError("Channel admission belongs to another generation")

    def _admit(
        self,
        lease: CycleLease,
        projection: ChannelStateProjection,
        *,
        force_baseline: bool = False,
        can_admit: Callable[[HouseFact, AppendOrder], bool] | None = None,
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
            force_assertion=force_baseline,
            can_admit_baseline=can_admit,
        )

    def initial(
        self,
        lease: CycleLease,
        observation: CanonicalChannelObservation,
        *,
        force_baseline: bool = False,
        can_admit: Callable[[HouseFact, AppendOrder], bool] | None = None,
    ) -> AcceptedStateTransition | None:
        """Admit the current-cycle initial/recovery assertion at the barrier."""
        self._active(lease)
        projection = self._projector.initial(observation, barrier_when=lease.tick.when)
        return self._admit(
            lease, projection, force_baseline=force_baseline, can_admit=can_admit
        )

    def changed(
        self, lease: CycleLease, edge: NormalizedActuatorObservationEdge
    ) -> AcceptedStateTransition | None:
        """Admit an actual changed edge at its assigned ingress instant."""
        self._active(lease)
        return self._admit(lease, self._projector.changed(edge))

    def unavailable(
        self,
        lease: CycleLease,
        actuator_id: str,
        controlled_channel: str,
        *,
        force_baseline: bool = False,
        can_admit: Callable[[HouseFact, AppendOrder], bool] | None = None,
    ) -> AcceptedStateTransition | None:
        """Admit absence at the cycle barrier without fabricating an edge."""
        self._active(lease)
        return self._admit(
            lease,
            self._projector.unavailable(actuator_id, controlled_channel, when=lease.tick.when),
            force_baseline=force_baseline,
            can_admit=can_admit,
        )
