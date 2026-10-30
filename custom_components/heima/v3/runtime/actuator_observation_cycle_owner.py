"""Synchronous handoff of Actuator observations into one loss-free cycle batch."""

from collections.abc import Callable, Mapping

from ..contracts.fact_sources import UserActor
from ..contracts.fact_state import state_identity_key
from ..contracts.house_facts import HouseFact
from ..storage.active_cycle_queue_owner import ActiveCycleQueueOwner
from ..storage.loss_free_cycle_owner import LossFreeCycleOwner
from .actuator_channel_state_admission import ChannelStateAdmission
from .actuator_channel_state_claims import actuator_channel_state_claims
from .actuator_observation_edge import (
    CanonicalChannelObservation,
    NormalizedActuatorObservationEdge,
)
from .actuator_staging import StagedActuatorInventory
from .cycle_runner import CycleLease
from .event_buffer import EventOccurrenceBuffer
from .event_claim_admission import EventClaimAdmission
from .history_view_requirement_staging import EventBufferStream
from .in_process_continuity import InProcessContinuity
from .manual_control_edge_bridge import emit_manual_control_from_observation
from .manual_control_event import ManualControlEventProducer
from .state_acceptance import (
    AcceptedStateTransition,
    AppendOrder,
    StateAcceptanceCoordinator,
)
from .state_buffer import StateTransitionBuffer
from .state_producers import ActiveStateGeneration, PreparedStateProducerGeneration


class ActuatorObservationCycleOwner:
    """Forward each accepted state before another append; pair verified manual edges.

    The caller supplies a trusted normalized edge and owns cycle abort/gap handling
    if this port blocks. Queue admission is not durable: only the outer cycle's
    matched SQLite batch COMMIT persists the pair atomically.
    """

    def __init__(
        self,
        *,
        actuators: StagedActuatorInventory,
        generation: PreparedStateProducerGeneration,
        read_active: ActiveStateGeneration,
        coordinator: StateAcceptanceCoordinator,
        lease: CycleLease,
        batch: LossFreeCycleOwner | ActiveCycleQueueOwner,
        state_buffer: StateTransitionBuffer,
        event_claims: EventClaimAdmission,
        event_buffer: EventOccurrenceBuffer,
        continuity: InProcessContinuity,
    ) -> None:
        coordinator.require_current_cycle(lease.state)
        for claim in actuator_channel_state_claims(actuators):
            state_buffer.effective_horizon(
                state_identity_key(claim.fact_type, claim.where)
            )
        for actuator in actuators.actuators:
            if not actuator.channels:
                continue
            declaration = event_claims.composition.event_by_key.get(
                ("actuator.manual_control", actuator.where)
            )
            if (
                declaration is None
                or declaration.owner_id != "layer0.manual_control_ingress"
            ):
                raise ValueError(
                    "Actuator manual event needs an exact staged declaration"
                )
            event_buffer.effective_horizon(
                EventBufferStream("actuator.manual_control", actuator.where)
            )
        admission = ChannelStateAdmission(
            actuators, generation, read_active, coordinator
        )
        ingress = batch.bind_event_ingress(
            cycle=lease.state,
            coordinator=coordinator,
            claims=event_claims,
            buffer=event_buffer,
            continuity=continuity,
            producer_id="layer0.manual_control_ingress",
        )
        self._lease = lease
        self._coordinator = coordinator
        self._admission = admission
        self._batch = batch
        self._state_buffer = state_buffer
        self._manual = ManualControlEventProducer(actuators, ingress)
        self._blocked = False

    def _require_active(self) -> None:
        if self._blocked:
            raise RuntimeError("Actuator observation cycle is blocked")
        self._coordinator.require_current_cycle(self._lease.state)

    def _forward(
        self, transition: AcceptedStateTransition | None
    ) -> AcceptedStateTransition | None:
        if transition is not None:
            self._state_buffer.append(transition)
            self._batch.admit_state(transition)
        return transition

    def initial(
        self,
        observation: CanonicalChannelObservation,
        *,
        force_baseline: bool = False,
        can_admit: Callable[[HouseFact, AppendOrder], bool] | None = None,
    ) -> AcceptedStateTransition | None:
        """Forward a first available observation at the barrier instant."""
        self._require_active()
        try:
            return self._forward(
                self._admission.initial(
                    self._lease,
                    observation,
                    force_baseline=force_baseline,
                    can_admit=can_admit,
                )
            )
        except Exception:
            self._blocked = True
            raise

    def unavailable(
        self,
        actuator_id: str,
        controlled_channel: str,
        *,
        force_baseline: bool = False,
        can_admit: Callable[[HouseFact, AppendOrder], bool] | None = None,
    ) -> AcceptedStateTransition | None:
        """Forward availability loss without inventing a physical edge."""
        self._require_active()
        try:
            return self._forward(
                self._admission.unavailable(
                    self._lease,
                    actuator_id,
                    controlled_channel,
                    force_baseline=force_baseline,
                    can_admit=can_admit,
                )
            )
        except Exception:
            self._blocked = True
            raise

    def changed(
        self,
        edge: NormalizedActuatorObservationEdge,
        *,
        user_actor: UserActor | None = None,
    ) -> AcceptedStateTransition:
        """Forward state then the verified manual event into the same ordered batch."""
        self._require_active()
        try:
            if edge.origin != "manual" and user_actor is not None:
                raise ValueError("Nonmanual edge cannot carry a UserActor")
            transition = self._admission.changed(self._lease, edge)
            if transition is None:
                raise ValueError("Changed edge produced no state transition")
            if transition.fact.when != edge.when:
                raise ValueError("Changed state lost its observation instant")
            if edge.origin == "manual":
                value = transition.fact.value
                if (
                    not isinstance(value, Mapping)
                    or value.get("control_edge_id") != edge.edge_id
                ):
                    raise ValueError("Manual state lost its control edge id")
            self._forward(transition)
            if edge.origin == "manual" and not emit_manual_control_from_observation(
                edge,
                user_actor=user_actor,
                correlation_id=self._lease.state.correlation_id,
                producer=self._manual,
            ):
                raise RuntimeError("Manual edge did not enter the claimed event batch")
            return transition
        except Exception:
            self._blocked = True
            raise
