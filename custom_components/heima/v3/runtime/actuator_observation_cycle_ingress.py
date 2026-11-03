"""Serialize trusted canonical channel reports through one active cycle lease."""

from collections.abc import Callable
from dataclasses import replace

from ..contracts.fact_sources import UserActor
from ..contracts.house_facts import HouseFact
from .actuator_observation_cycle_owner import ActuatorObservationCycleOwner
from .actuator_observation_edge import (
    ActuatorObservationEdgeNormalizer,
    CanonicalChannelObservation,
    NormalizedActuatorObservationEdge,
    VerifiedObservationOrigin,
)
from .cycle_runner import CycleLease
from .state_acceptance import (
    AcceptedStateTransition,
    AppendOrder,
    StateAcceptanceCoordinator,
)


class ActuatorObservationCycleIngress:
    """Bind a process-local normalizer to an ordered state/manual cycle batch.

    The caller has already proved source freshness, facet extraction and origin.
    A failed call blocks this ingress; its enclosing cycle must be aborted.
    Reuse the normalizer across cycles of one staged channel generation only.
    """

    def __init__(
        self,
        normalizer: ActuatorObservationEdgeNormalizer,
        owner: ActuatorObservationCycleOwner,
        coordinator: StateAcceptanceCoordinator,
        lease: CycleLease,
        on_changed_edge: Callable[[NormalizedActuatorObservationEdge, UserActor | None], None]
        | None = None,
        on_observation_lost: Callable[[str, str], None] | None = None,
    ) -> None:
        coordinator.require_current_cycle(lease.state)
        self._normalizer = normalizer
        self._owner = owner
        self._coordinator = coordinator
        self._lease = lease
        self._on_changed_edge = on_changed_edge
        self._on_observation_lost = on_observation_lost
        self._blocked = False

    @property
    def blocked(self) -> bool:
        return self._blocked

    def _active(self) -> None:
        if self._blocked:
            raise RuntimeError("Actuator observation ingress is blocked")
        self._coordinator.require_current_cycle(self._lease.state)

    def needs_origin(self, observation: CanonicalChannelObservation) -> bool:
        """Only a changed report can consume a call or produce a manual edge."""
        self._active()
        previous = self._normalizer.snapshot(
            observation.actuator_id, observation.controlled_channel
        )
        return previous is not None and previous.facets != observation.observed_facets

    def observe(
        self,
        observation: CanonicalChannelObservation,
        origin: VerifiedObservationOrigin,
        *,
        user_actor: UserActor | None = None,
        reassert_baseline: bool = False,
        can_admit: Callable[[HouseFact, AppendOrder], bool] | None = None,
    ) -> AcceptedStateTransition | None:
        """Admit a first available state or one changed physical edge."""
        self._active()
        try:
            observation.__post_init__()
            origin.__post_init__()
            if user_actor is not None and type(user_actor) is not UserActor:
                raise TypeError("Actuator ingress needs an authenticated UserActor")
            if observation.when > self._lease.tick.when:
                raise ValueError("Observation instant exceeds the cycle barrier")
            if not self._normalizer.has_baseline(
                observation.actuator_id, observation.controlled_channel
            ):
                result = self._owner.initial(
                    observation,
                    force_baseline=reassert_baseline,
                    can_admit=can_admit,
                )
                if self._normalizer.observe(observation, origin) is not None:
                    raise RuntimeError("First available observation was not a baseline")
                return result
            edge = self._normalizer.observe(observation, origin)
            if edge is None:
                return (
                    self._owner.initial(observation, force_baseline=True, can_admit=can_admit)
                    if reassert_baseline
                    else None
                )
            assigned = self._coordinator.normalize_ingress_instant(
                self._lease.state, observation.when
            )
            assigned_edge = replace(edge, when=assigned)
            result = self._owner.changed(assigned_edge, user_actor=user_actor)
            if self._on_changed_edge is not None:
                self._on_changed_edge(assigned_edge, user_actor)
            return result
        except Exception:
            self._blocked = True
            raise

    def unavailable(
        self,
        actuator_id: str,
        controlled_channel: str,
        *,
        reassert_baseline: bool = False,
        can_admit: Callable[[HouseFact, AppendOrder], bool] | None = None,
    ) -> AcceptedStateTransition | None:
        """Break the observation epoch only after forwarding availability loss."""
        self._active()
        try:
            result = self._owner.unavailable(
                actuator_id,
                controlled_channel,
                force_baseline=reassert_baseline,
                can_admit=can_admit,
            )
            self._normalizer.mark_unavailable(actuator_id, controlled_channel)
            if self._on_observation_lost is not None:
                self._on_observation_lost(actuator_id, controlled_channel)
            return result
        except Exception:
            self._blocked = True
            raise
