"""Bounded, pure projection of registered Actuator channel observations."""

from dataclasses import dataclass
from hashlib import sha256

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.instants import EvidenceInstant, validate_instant
from ..contracts.payloads import PreparedPayload, freeze_house_fact_value
from .actuator_observation_edge import (
    CanonicalChannelObservation,
    NormalizedActuatorObservationEdge,
    VerifiedObservationOrigin,
)
from .actuator_staging import ActuatorChannel, StagedActuatorInventory
from .producer_staging import StaticStateClaim

type _ChannelKey = tuple[str, str]


@dataclass(frozen=True, slots=True)
class ChannelStateProjection:
    """A fact candidate; the cycle owner assigns source, order and durability."""

    claim: StaticStateClaim
    when: EvidenceInstant
    value: PreparedPayload | None
    available: bool


class ChannelStateProjector:
    """Validate normalized shape against exact staged channels.

    The HA boundary owns facet extraction, origin proof and edge identity.
    This port cannot confer HA authority. Its output preserves the edge instant;
    a later coordinator must admit that instant within the cycle interval.
    """

    def __init__(self, actuators: StagedActuatorInventory) -> None:
        if type(actuators) is not StagedActuatorInventory:
            raise TypeError("Channel projection needs staged Actuators")
        channels: dict[_ChannelKey, tuple[ActuatorChannel, StaticStateClaim]] = {}
        for actuator in actuators.actuators:
            for channel in actuator.channels:
                key = (actuator.actuator_id, channel.controlled_channel)
                digest = sha256(canonical_json_bytes(list(key))).hexdigest()
                claim = StaticStateClaim(
                    f"actuator.channel_state.{digest}",
                    actuator.where,
                    "layer0.channel_observation",
                )
                channels[key] = (channel, claim)
        self._channels = channels

    def _bound(self, key: _ChannelKey) -> tuple[ActuatorChannel, StaticStateClaim]:
        try:
            return self._channels[key]
        except KeyError as error:
            raise ValueError("Observation addresses no registered Actuator channel") from error

    def initial(
        self, observation: CanonicalChannelObservation, *, barrier_when: EvidenceInstant
    ) -> ChannelStateProjection:
        """Project startup, availability recovery or durable-only re-seed."""
        if type(observation) is not CanonicalChannelObservation:
            raise TypeError("Initial channel state needs a canonical observation")
        observation.__post_init__()
        validate_instant(barrier_when)
        channel, claim = self._bound((observation.actuator_id, observation.controlled_channel))
        value = self._value(
            observation.actuator_id,
            channel,
            observation.observed_facets,
            (),
            None,
            "initial",
        )
        return ChannelStateProjection(claim, barrier_when, value, True)

    def changed(self, edge: NormalizedActuatorObservationEdge) -> ChannelStateProjection:
        """Preserve exact physical-edge instant and manual join id, when proven."""
        if type(edge) is not NormalizedActuatorObservationEdge:
            raise TypeError("Physical channel state needs a normalized edge")
        channel, claim = self._bound((edge.actuator_id, edge.controlled_channel))
        CanonicalChannelObservation(
            edge.actuator_id, edge.controlled_channel, edge.observed_facets, edge.when
        )
        VerifiedObservationOrigin(edge.origin, edge.origin_proof)
        if (
            type(edge.edge_id) is not str
            or not edge.edge_id
            or type(edge.changed_facets) is not tuple
            or not edge.changed_facets
            or any(type(facet) is not str for facet in edge.changed_facets)
            or tuple(sorted(set(edge.changed_facets))) != edge.changed_facets
        ):
            raise ValueError("Physical edge needs unique canonical changed facets and id")
        value = self._value(
            edge.actuator_id,
            channel,
            edge.observed_facets,
            edge.changed_facets,
            edge.edge_id if edge.origin == "manual" else None,
            edge.origin,
        )
        return ChannelStateProjection(claim, edge.when, value, True)

    def unavailable(
        self, actuator_id: str, controlled_channel: str, *, when: EvidenceInstant
    ) -> ChannelStateProjection:
        """Represent lost observation without a value, origin or control edge."""
        validate_instant(when)
        _, claim = self._bound((actuator_id, controlled_channel))
        return ChannelStateProjection(claim, when, None, False)

    @staticmethod
    def _value(
        actuator_id: str,
        channel: ActuatorChannel,
        facets: tuple[tuple[str, str], ...],
        changed: tuple[str, ...],
        edge_id: str | None,
        origin: str,
    ) -> PreparedPayload:
        return freeze_house_fact_value(
            {
                "actuator_id": actuator_id,
                "controlled_channel": channel.controlled_channel,
                "observable_state_contract_id": channel.observable_state_contract_id,
                "observed_facets": dict(facets),
                "changed_facets": list(changed),
                "control_edge_id": edge_id,
                "origin": origin,
            }
        )
