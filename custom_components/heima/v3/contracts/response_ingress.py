"""Closed declarations and verified answers for Layer-0 response ingress."""

from dataclasses import dataclass
from typing import Literal

from .fact_sources import UserActor
from .instants import EvidenceInstant, parse_instant

type ResponseActorCategory = Literal["resident", "admin"]
type ResponseOwnerId = Literal[
    "layer0.recovery_confirmation", "layer5.household_consent", "layer5.advisory_feedback"
]


@dataclass(frozen=True, slots=True)
class ResponseRequestDeclaration:
    request_id: str
    owner_id: ResponseOwnerId
    allowed_actions: frozenset[str]
    admitted_actors: frozenset[ResponseActorCategory]
    expires_at: EvidenceInstant | None

    def __post_init__(self) -> None:
        if type(self.request_id) is not str or not self.request_id:
            raise ValueError("Response request needs an id")
        if self.owner_id not in (
            "layer0.recovery_confirmation",
            "layer5.household_consent",
            "layer5.advisory_feedback",
        ):
            raise ValueError("Response owner is not registered")
        if type(self.allowed_actions) is not frozenset or not self.allowed_actions:
            raise ValueError("Response request needs allowed actions")
        for action in self.allowed_actions:
            if type(action) is not str or not action:
                raise ValueError("Response action must be nonempty text")
        if type(self.admitted_actors) is not frozenset or not self.admitted_actors:
            raise ValueError("Response request needs admitted actors")
        if not self.admitted_actors <= {"resident", "admin"}:
            raise ValueError("Unknown response actor category")
        if self.expires_at is not None:
            parse_instant(self.expires_at)


@dataclass(frozen=True, slots=True)
class VerifiedResponse:
    request_id: str
    owner_id: ResponseOwnerId
    action: str
    actor: UserActor
    actor_ref: str
    ingress_id: str
    received_at: EvidenceInstant
    correlation_id: str

    def __post_init__(self) -> None:
        for value in (
            self.request_id,
            self.action,
            self.actor_ref,
            self.ingress_id,
            self.correlation_id,
        ):
            if type(value) is not str or not value:
                raise ValueError("Verified response identity must be nonempty")
        if type(self.actor) is not UserActor:
            raise TypeError("Verified response requires UserActor")
        parse_instant(self.received_at)
