"""Process-local, origin-independent divergence holds for confirmed channels."""

from dataclasses import dataclass, replace
from datetime import timedelta
from hashlib import sha256
from secrets import token_hex
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_sources import ControlActor
from ..contracts.instants import EvidenceInstant, format_instant, parse_instant
from ..contracts.timing import Window
from .actuator_observation_edge import (
    NormalizedActuatorObservationEdge,
    ObservationOrigin,
    ObservationOriginProof,
)

type ChannelKey = tuple[str, str]


def facet_fingerprint(values: dict[str, str]) -> str:
    return sha256(canonical_json_bytes(values)).hexdigest()


type HoldEvent = Literal["activated", "updated", "converged", "expired", "invalidated"]
type InvalidationReason = Literal[
    "observation_lost",
    "configuration_changed",
    "authority_revoked",
    "removed_or_rebound",
    "expectation_superseded",
]


@dataclass(frozen=True, slots=True)
class ConfirmedChannelTarget:
    """One admitted Reaction target physically confirmed in this observation epoch."""

    actuator_id: str
    controlled_channel: str
    reaction_id: str
    reaction_generation_id: str
    reaction_activation_id: str
    target_fingerprint: str
    expected_facets: tuple[tuple[str, str], ...]
    epoch_id: str
    confirmed_revision: int
    hold_duration: Window

    @property
    def key(self) -> ChannelKey:
        return self.actuator_id, self.controlled_channel

    def __post_init__(self) -> None:
        if any(
            not value
            for value in (
                self.actuator_id,
                self.controlled_channel,
                self.reaction_id,
                self.reaction_generation_id,
                self.reaction_activation_id,
                self.target_fingerprint,
                self.epoch_id,
            )
        ):
            raise ValueError("Confirmed target needs complete identities")
        if self.confirmed_revision < 0:
            raise ValueError("Confirmed revision cannot be negative")
        keys = tuple(name for name, _ in self.expected_facets)
        if not keys or keys != tuple(sorted(set(keys))):
            raise ValueError("Confirmed target needs canonical expected facets")
        Window(self.hold_duration.seconds)


@dataclass(frozen=True, slots=True)
class HoldAdmissionEntry:
    actuator_id: str
    controlled_channel: str
    hold_id: str
    release_owner_activation_id: str
    divergent_facets: tuple[str, ...]
    scope: Literal["channel"]
    expires_at: EvidenceInstant

    @property
    def key(self) -> ChannelKey:
        return self.actuator_id, self.controlled_channel


@dataclass(frozen=True, slots=True)
class HoldAdmissionView:
    entries: tuple[HoldAdmissionEntry, ...]
    actuator_generation_fingerprint: str
    fingerprint: str


@dataclass(frozen=True, slots=True)
class HoldTransition:
    operation_id: str
    event: HoldEvent
    entry: HoldAdmissionEntry
    target: ConfirmedChannelTarget
    observed_facets: tuple[tuple[str, str], ...]
    observed_revision: int
    observed_at: EvidenceInstant
    origin: ObservationOrigin
    origin_proof: ObservationOriginProof
    manual_actor: ControlActor | None
    invalidation_reason: InvalidationReason | None = None


@dataclass(slots=True)
class _LiveHold:
    entry: HoldAdmissionEntry
    target: ConfirmedChannelTarget
    observed_facets: tuple[tuple[str, str], ...]
    observed_revision: int
    origin: ObservationOrigin
    origin_proof: ObservationOriginProof
    manual_actor: ControlActor | None
    last_operation_id: str


@dataclass(frozen=True, slots=True)
class LiveHoldSnapshot:
    entry: HoldAdmissionEntry
    target: ConfirmedChannelTarget
    observed_facets: tuple[tuple[str, str], ...]
    observed_revision: int
    origin: ObservationOrigin
    origin_proof: ObservationOriginProof
    manual_actor: ControlActor | None
    last_operation_id: str


class DivergenceHoldManager:
    """Retain at most one fixed-duration hold per registered channel.

    Only Layer 5 may register a confirmed target. An observation break removes
    that target, so the first returning baseline can never create a hold.
    """

    def __init__(
        self,
        registered_channels: frozenset[ChannelKey],
        actuator_generation_fingerprint: str,
    ) -> None:
        if not actuator_generation_fingerprint:
            raise ValueError("Hold manager needs an Actuator generation")
        self._channels = registered_channels
        self._generation_fingerprint = actuator_generation_fingerprint
        self._targets: dict[ChannelKey, ConfirmedChannelTarget] = {}
        self._holds: dict[ChannelKey, _LiveHold] = {}

    def reconfigure(
        self,
        registered_channels: frozenset[ChannelKey],
        actuator_generation_fingerprint: str,
    ) -> None:
        """Update channel inventory while retaining live hold deadlines."""
        if not actuator_generation_fingerprint:
            raise ValueError("Hold manager needs an Actuator generation")
        if self._holds.keys() - registered_channels:
            raise ValueError("Cannot remove a channel with a live hold")
        self._targets = {
            key: target for key, target in self._targets.items() if key in registered_channels
        }
        self._channels = registered_channels
        self._generation_fingerprint = actuator_generation_fingerprint

    def last_operation_id(self, key: ChannelKey) -> str | None:
        hold = self._holds.get(key)
        return None if hold is None else hold.last_operation_id

    def confirm(self, target: ConfirmedChannelTarget) -> None:
        """Install only a physically confirmed, current-generation expectation."""
        target.__post_init__()
        if target.key not in self._channels:
            raise ValueError("Confirmed target has no registered channel")
        if target.key in self._holds:
            raise ValueError("A held channel cannot receive a new expectation")
        self._targets[target.key] = target

    def observe(
        self, edge: NormalizedActuatorObservationEdge, *, manual_actor: ControlActor | None = None
    ) -> HoldTransition | None:
        """Apply one deduplicated physical edge after confirmation.

        The edge origin was verified when classified; the only caller derives
        `manual_actor` from that proof (P-12: no internal re-check).
        """
        key = edge.actuator_id, edge.controlled_channel
        target = self._targets.get(key)
        if target is None or edge.epoch_id != target.epoch_id:
            return None
        if edge.revision <= target.confirmed_revision or edge.origin == "heima":
            return None
        expected = dict(target.expected_facets)
        observed = dict(edge.observed_facets)
        divergent = tuple(name for name in sorted(expected) if observed.get(name) != expected[name])
        live = self._holds.get(key)
        if live is not None:
            if edge.revision <= live.observed_revision:
                return None
            if divergent:
                if (
                    divergent == live.entry.divergent_facets
                    and edge.observed_facets == live.observed_facets
                ):
                    return None
                live.entry = replace(live.entry, divergent_facets=divergent)
                live.observed_facets = edge.observed_facets
                live.observed_revision = edge.revision
                live.origin = edge.origin
                live.origin_proof = edge.origin_proof
                live.manual_actor = manual_actor
                operation_id = token_hex(16)
                live.last_operation_id = operation_id
                return HoldTransition(
                    operation_id,
                    "updated",
                    live.entry,
                    target,
                    edge.observed_facets,
                    edge.revision,
                    edge.when,
                    edge.origin,
                    edge.origin_proof,
                    manual_actor,
                )
            del self._holds[key]
            return HoldTransition(
                token_hex(16),
                "converged",
                live.entry,
                target,
                edge.observed_facets,
                edge.revision,
                edge.when,
                edge.origin,
                edge.origin_proof,
                manual_actor,
            )
        if not divergent:
            return None
        expires_at = format_instant(
            parse_instant(edge.when) + timedelta(seconds=target.hold_duration.seconds)
        )
        entry = HoldAdmissionEntry(
            edge.actuator_id,
            edge.controlled_channel,
            token_hex(16),
            target.reaction_activation_id,
            divergent,
            "channel",
            expires_at,
        )
        operation_id = token_hex(16)
        self._holds[key] = _LiveHold(
            entry,
            target,
            edge.observed_facets,
            edge.revision,
            edge.origin,
            edge.origin_proof,
            manual_actor,
            operation_id,
        )
        return HoldTransition(
            operation_id,
            "activated",
            entry,
            target,
            edge.observed_facets,
            edge.revision,
            edge.when,
            edge.origin,
            edge.origin_proof,
            manual_actor,
        )

    def observation_lost(self, key: ChannelKey, when: EvidenceInstant) -> HoldTransition | None:
        """Invalidate a live hold and its expectation before the next baseline."""
        self._targets.pop(key, None)
        live = self._holds.pop(key, None)
        if live is None:
            return None
        return HoldTransition(
            token_hex(16),
            "invalidated",
            live.entry,
            live.target,
            live.observed_facets,
            live.observed_revision,
            when,
            live.origin,
            live.origin_proof,
            live.manual_actor,
            "observation_lost",
        )

    def invalidate(
        self, key: ChannelKey, when: EvidenceInstant, reason: InvalidationReason
    ) -> HoldTransition | None:
        """Clear a revoked or replaced expectation and its live hold."""
        self._targets.pop(key, None)
        live = self._holds.pop(key, None)
        if live is None:
            return None
        return HoldTransition(
            token_hex(16),
            "invalidated",
            live.entry,
            live.target,
            live.observed_facets,
            live.observed_revision,
            when,
            live.origin,
            live.origin_proof,
            live.manual_actor,
            reason,
        )

    def expire(self, key: ChannelKey, hold_id: str, when: EvidenceInstant) -> HoldTransition | None:
        """A matched monotonic deadline retires only its own active hold."""
        live = self._holds.get(key)
        if live is None or live.entry.hold_id != hold_id:
            return None
        del self._holds[key]
        return HoldTransition(
            token_hex(16),
            "expired",
            live.entry,
            live.target,
            live.observed_facets,
            live.observed_revision,
            when,
            live.origin,
            live.origin_proof,
            live.manual_actor,
        )

    def view(self) -> HoldAdmissionView:
        entries = tuple(self._holds[key].entry for key in sorted(self._holds))
        fingerprint = sha256(
            canonical_json_bytes((entries, self._generation_fingerprint))
        ).hexdigest()
        return HoldAdmissionView(entries, self._generation_fingerprint, fingerprint)

    @property
    def live_holds(self) -> tuple[LiveHoldSnapshot, ...]:
        return tuple(
            LiveHoldSnapshot(
                hold.entry,
                hold.target,
                hold.observed_facets,
                hold.observed_revision,
                hold.origin,
                hold.origin_proof,
                hold.manual_actor,
                hold.last_operation_id,
            )
            for key in sorted(self._holds)
            for hold in (self._holds[key],)
        )
