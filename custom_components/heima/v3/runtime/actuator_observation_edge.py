"""Process-local physical edges from already normalized Actuator channel facets.

The trusted HA/core adapter owns channel registration, facet extraction, bounds,
and provenance verification. This module compares only validated canonical
snapshots; it cannot infer a user or a physical command from state alone.
"""

import json
from dataclasses import dataclass
from re import fullmatch
from secrets import token_hex
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.instants import EvidenceInstant, validate_instant

type ObservationOrigin = Literal[
    "heima", "manual", "external_automation", "external_integration", "unknown"
]
type ObservationOriginProof = Literal[
    "direct_authenticated_command",
    "approved_physical_control",
    "automation_execution",
    "integration_link",
    "none",
]

_PROOFS: dict[ObservationOrigin, frozenset[ObservationOriginProof]] = {
    "heima": frozenset({"none"}),
    "manual": frozenset({"direct_authenticated_command", "approved_physical_control"}),
    "external_automation": frozenset({"automation_execution"}),
    "external_integration": frozenset({"integration_link"}),
    "unknown": frozenset({"none"}),
}


@dataclass(frozen=True, slots=True)
class VerifiedObservationOrigin:
    """Closed proof class supplied only after trusted ingress verification."""

    origin: ObservationOrigin
    proof: ObservationOriginProof

    def __post_init__(self) -> None:
        if self.origin not in _PROOFS or self.proof not in _PROOFS[self.origin]:
            raise ValueError("Observation origin has no matching proof class")


@dataclass(frozen=True, slots=True)
class CanonicalChannelObservation:
    """Complete canonical facet snapshot from a staged core channel binding."""

    actuator_id: str
    controlled_channel: str
    observed_facets: tuple[tuple[str, str], ...]
    when: EvidenceInstant

    def __post_init__(self) -> None:
        for value in (self.actuator_id, self.controlled_channel):
            if type(value) is not str or not value:
                raise ValueError("Observation needs a registered channel identity")
            canonical_json_bytes(value)
        validate_instant(self.when)
        if not self.observed_facets:
            raise ValueError("Observation needs a complete nonempty facet snapshot")
        keys: list[str] = []
        for pair in self.observed_facets:
            if len(pair) != 2:
                raise ValueError("Observation facet must be a canonical pair")
            key, value = pair
            if type(key) is not str or fullmatch(r"[a-z][a-z0-9_]*", key) is None:
                raise ValueError("Observation facet has an invalid key")
            if len(key.encode("utf-8")) > 64 or type(value) is not str:
                raise ValueError("Observation facet key or value is invalid")
            try:
                parsed = json.loads(value)
            except (json.JSONDecodeError, ValueError) as error:
                raise ValueError("Observation facet is not canonical JSON") from error
            if isinstance(parsed, dict) or canonical_json_bytes(parsed).decode("utf-8") != value:
                raise ValueError("Observation facet is not canonical scalar JSON text")
            keys.append(key)
        if keys != sorted(set(keys)):
            raise ValueError("Observation facets need canonical unique key order")


@dataclass(frozen=True, slots=True)
class NormalizedActuatorObservationEdge:
    actuator_id: str
    controlled_channel: str
    edge_id: str
    epoch_id: str
    revision: int
    observed_facets: tuple[tuple[str, str], ...]
    changed_facets: tuple[str, ...]
    when: EvidenceInstant
    origin: ObservationOrigin
    origin_proof: ObservationOriginProof


@dataclass(slots=True)
class _ChannelObservationState:
    epoch_id: str
    revision: int
    facets: tuple[tuple[str, str], ...] | None


@dataclass(frozen=True, slots=True)
class ChannelObservationSnapshot:
    epoch_id: str
    revision: int
    facets: tuple[tuple[str, str], ...]


class ActuatorObservationEdgeNormalizer:
    """Suppress identical reports and mint one identity per valid physical edge.

    Each instance belongs to one process and one staged channel generation.
    Recreate it after a process restart or a channel rebind.
    """

    def __init__(self) -> None:
        self._channels: dict[tuple[str, str], _ChannelObservationState] = {}

    def has_baseline(self, actuator_id: str, controlled_channel: str) -> bool:
        """Report whether this process epoch has an available channel snapshot."""
        return (actuator_id, controlled_channel) in self._channels

    def snapshot(
        self, actuator_id: str, controlled_channel: str
    ) -> ChannelObservationSnapshot | None:
        current = self._channels.get((actuator_id, controlled_channel))
        if current is None or current.facets is None:
            return None
        return ChannelObservationSnapshot(current.epoch_id, current.revision, current.facets)

    def mark_unavailable(self, actuator_id: str, controlled_channel: str) -> None:
        """Break the observation epoch; recovery's first reading is a baseline."""
        if not actuator_id:
            raise ValueError("Unavailable channel needs Actuator id")
        if not controlled_channel:
            raise ValueError("Unavailable channel needs controlled channel")
        self._channels.pop((actuator_id, controlled_channel), None)

    def observe(
        self,
        observation: CanonicalChannelObservation,
        origin: VerifiedObservationOrigin,
    ) -> NormalizedActuatorObservationEdge | None:
        """Return an edge only when a canonical physical facet changes."""
        observation.__post_init__()
        origin.__post_init__()
        key = (observation.actuator_id, observation.controlled_channel)
        current = self._channels.get(key)
        if current is None:
            self._channels[key] = _ChannelObservationState(
                token_hex(16), 0, observation.observed_facets
            )
            return None
        if current.facets == observation.observed_facets:
            return None
        prior = dict(current.facets or ())
        latest = dict(observation.observed_facets)
        changed = tuple(
            sorted(key for key in prior.keys() | latest.keys() if prior.get(key) != latest.get(key))
        )
        edge = NormalizedActuatorObservationEdge(
            observation.actuator_id,
            observation.controlled_channel,
            token_hex(16),
            current.epoch_id,
            current.revision + 1,
            observation.observed_facets,
            changed,
            observation.when,
            origin.origin,
            origin.proof,
        )
        current.facets = observation.observed_facets
        current.revision += 1
        return edge
