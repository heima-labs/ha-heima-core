"""Generation-scoped members pushed from Layer 2 to Layer-0 Recovery."""

from dataclasses import dataclass
from hashlib import sha256
from typing import Literal

from .canonical_json import canonical_json_bytes

type RecoveryObservationKind = Literal["sensor", "actuator_channel", "power_evidence"]


@dataclass(frozen=True, slots=True)
class RecoveryObservationMember:
    member_key: str
    kind: RecoveryObservationKind

    def __post_init__(self) -> None:
        if type(self.member_key) is not str or not self.member_key:
            raise ValueError("Recovery member needs a nonempty canonical key")
        canonical_json_bytes(self.member_key)
        if self.kind not in ("sensor", "actuator_channel", "power_evidence"):
            raise ValueError("Unknown recovery observation kind")
        if self.kind == "actuator_channel":
            parts = self.member_key.split("/")
            if len(parts) != 2 or not all(parts):
                raise ValueError("Actuator member key requires actuator/channel")


def _ordered(members: tuple[RecoveryObservationMember, ...]) -> bool:
    return members == tuple(sorted(members, key=lambda member: (member.kind, member.member_key)))


def _fingerprint(generation_id: str, members: tuple[RecoveryObservationMember, ...]) -> str:
    return sha256(canonical_json_bytes([generation_id, members])).hexdigest()


@dataclass(frozen=True, slots=True)
class RecoveryObservationSet:
    generation_id: str
    members: tuple[RecoveryObservationMember, ...]
    fingerprint: str

    def __post_init__(self) -> None:
        if type(self.generation_id) is not str or not self.generation_id:
            raise ValueError("Recovery observation set needs a generation id")
        canonical_json_bytes(self.generation_id)
        if type(self.members) is not tuple:
            raise TypeError("Recovery observation members require an immutable tuple")
        for member in self.members:
            if type(member) is not RecoveryObservationMember:
                raise TypeError("Recovery set needs concrete members")
            RecoveryObservationMember.__post_init__(member)
        identities = tuple((member.kind, member.member_key) for member in self.members)
        if len(set(identities)) != len(identities) or not _ordered(self.members):
            raise ValueError("Recovery members must be unique and canonical")
        if sum(member.kind == "power_evidence" for member in self.members) > 1:
            raise ValueError("Recovery set permits one power-evidence member")
        if self.fingerprint != _fingerprint(self.generation_id, self.members):
            raise ValueError("Recovery observation set fingerprint mismatch")


def build_recovery_observation_set(
    generation_id: str, members: tuple[RecoveryObservationMember, ...]
) -> RecoveryObservationSet:
    if type(members) is not tuple:
        raise TypeError("Recovery observation members require a tuple")
    ordered = tuple(sorted(members, key=lambda member: (member.kind, member.member_key)))
    return RecoveryObservationSet(generation_id, ordered, _fingerprint(generation_id, ordered))
