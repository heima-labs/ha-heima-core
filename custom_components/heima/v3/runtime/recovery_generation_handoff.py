"""Layer-2 resolved Recovery membership prepared for one generation cutover."""

from dataclasses import dataclass
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.recovery_observations import (
    RecoveryObservationMember,
    RecoveryObservationSet,
    build_recovery_observation_set,
)
from .recovery_targets import RecoveryChannelIdentity, RecoveryChannelKey
from .sensor_staging import SensorCandidate

type PowerRecoveryPolicy = Literal["reconcile", "never", "require_confirmation"]


@dataclass(frozen=True, slots=True)
class ResolvedRecoveryChannel:
    """Narrow resolved output of Actuator staging, never a live registry lookup."""

    actuator_id: str
    controlled_channel: str
    power_recovery_policy: PowerRecoveryPolicy
    execution_semantic_fingerprint: str

    def __post_init__(self) -> None:
        for value in (
            self.actuator_id,
            self.controlled_channel,
            self.execution_semantic_fingerprint,
        ):
            if type(value) is not str or not value:
                raise ValueError("Resolved Recovery channel needs nonempty identifiers")
            canonical_json_bytes(value)
        if self.power_recovery_policy not in ("reconcile", "never", "require_confirmation"):
            raise ValueError("Unknown Actuator power recovery policy")


@dataclass(frozen=True, slots=True)
class RecoveryGenerationHandoff:
    observation_set: RecoveryObservationSet
    active_channels: tuple[tuple[RecoveryChannelKey, RecoveryChannelIdentity], ...]

    def __post_init__(self) -> None:
        RecoveryObservationSet.__post_init__(self.observation_set)
        keys = tuple(key for key, _ in self.active_channels)
        if keys != tuple(sorted(set(keys))):
            raise ValueError("Recovery channel handoff requires canonical unique keys")
        members = frozenset(self.observation_set.members)
        for (actuator_id, channel), (fingerprint, policy) in self.active_channels:
            if policy not in ("reconcile", "require_confirmation") or not fingerprint:
                raise ValueError("Recovery channel handoff has an invalid active identity")
            if (
                RecoveryObservationMember(f"{actuator_id}/{channel}", "actuator_channel")
                not in members
            ):
                raise ValueError("Recovery channel identity is absent from observation set")


def compose_recovery_generation_handoff(
    generation_id: str,
    sensors: SensorCandidate,
    channels: tuple[ResolvedRecoveryChannel, ...],
) -> RecoveryGenerationHandoff:
    """Stage the complete pushed set from the candidate's resolved declarations."""
    if type(sensors) is not SensorCandidate:
        raise TypeError("Recovery generation needs the staged Sensor candidate")
    if type(channels) is not tuple:
        raise TypeError("Recovery generation needs immutable resolved Actuator channels")
    members = []
    for sensor in sensors.sensors:
        role = sensor.recovery_observation
        if role != "none":
            kind: Literal["sensor", "power_evidence"] = (
                "power_evidence" if role == "power_evidence" else "sensor"
            )
            members.append(RecoveryObservationMember(sensor.sensor_id, kind))
    seen_keys: set[RecoveryChannelKey] = set()
    actuator_identity: dict[str, tuple[PowerRecoveryPolicy, str]] = {}
    active: list[tuple[RecoveryChannelKey, RecoveryChannelIdentity]] = []
    for channel in channels:
        if type(channel) is not ResolvedRecoveryChannel:
            raise TypeError("Recovery generation needs resolved Actuator channels")
        channel.__post_init__()
        key = (channel.actuator_id, channel.controlled_channel)
        if key in seen_keys:
            raise ValueError("Duplicate resolved Actuator channel")
        seen_keys.add(key)
        identity = (channel.power_recovery_policy, channel.execution_semantic_fingerprint)
        prior = actuator_identity.setdefault(channel.actuator_id, identity)
        if prior != identity:
            raise ValueError("One Actuator has inconsistent recovery semantics")
        if channel.power_recovery_policy == "never":
            continue
        members.append(
            RecoveryObservationMember(
                f"{channel.actuator_id}/{channel.controlled_channel}", "actuator_channel"
            )
        )
        active.append(
            (
                key,
                (channel.execution_semantic_fingerprint, channel.power_recovery_policy),
            )
        )
    observation_set = build_recovery_observation_set(generation_id, tuple(members))
    return RecoveryGenerationHandoff(observation_set, tuple(sorted(active)))
