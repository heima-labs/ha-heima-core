"""Process-local recovery confirmation, gated by durable transitions."""

import json
from dataclasses import dataclass, replace
from hashlib import sha256
from secrets import token_hex
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.deadlines import Unrepresentable, derive_instant
from ..contracts.fact_sources import UserActor
from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.location import Location
from ..contracts.timing import Window

RecoveryRequestState = Literal[
    "open", "approved", "dismissed", "invalidated", "cancelled", "expired"
]
_DAY_NS = 86_400_000_000_000
_ESCALATION_NS = 7_200_000_000_000


@dataclass(frozen=True, slots=True)
class RecoveryConfirmationProposal:
    recovery_episode_id: str
    actuator_id: str
    controlled_channel: str
    subject: Location
    proposed_facets: tuple[tuple[str, str], ...]
    proposal_fingerprint: str

    def __post_init__(self) -> None:
        for value in (
            self.recovery_episode_id,
            self.actuator_id,
            self.controlled_channel,
            self.proposal_fingerprint,
        ):
            if type(value) is not str or not value:
                raise ValueError("Recovery proposal identity must be nonempty text")
        if type(self.subject) is not Location:
            raise TypeError("Recovery proposal subject must be a Location")
        if type(self.proposed_facets) is not tuple or not self.proposed_facets:
            raise ValueError("Recovery proposal needs bounded facets")
        keys = []
        for item in self.proposed_facets:
            if type(item) is not tuple or len(item) != 2:
                raise TypeError("Recovery proposed facet must be a pair")
            key, value = item
            if type(key) is not str or not key or type(value) is not str:
                raise ValueError("Recovery proposed facets need text keys and values")
            try:
                decoded = json.loads(value)
            except json.JSONDecodeError as error:
                raise ValueError("Recovery proposed facet must be canonical JSON") from error
            if canonical_json_bytes(decoded).decode("utf-8") != value:
                raise ValueError("Recovery proposed facet must be canonical JSON")
            keys.append(key)
        if keys != sorted(set(keys)):
            raise ValueError("Recovery proposed facets need canonical unique order")


type RecoveryProposalOutcome = (
    RecoveryConfirmationProposal | Literal["already_satisfied", "inadmissible"]
)


@dataclass(frozen=True, slots=True)
class RecoveryConfirmationRequest:
    request_id: str
    recovery_episode_id: str
    actuator_channel_id: str
    generation_fingerprint: str
    proposal_fingerprint: str
    created_at: EvidenceInstant
    expires_at: EvidenceInstant
    state: RecoveryRequestState

    def __post_init__(self) -> None:
        for value in (
            self.request_id,
            self.recovery_episode_id,
            self.actuator_channel_id,
            self.generation_fingerprint,
            self.proposal_fingerprint,
        ):
            if type(value) is not str or not value:
                raise ValueError("Recovery request identity must be nonempty text")
        parse_instant(self.created_at)
        parse_instant(self.expires_at)
        if self.expires_at <= self.created_at:
            raise ValueError("Recovery request deadline must follow creation")
        if self.state not in (
            "open",
            "approved",
            "dismissed",
            "invalidated",
            "cancelled",
            "expired",
        ):
            raise ValueError("Unknown recovery request state")


@dataclass(frozen=True, slots=True)
class VerifiedRecoveryResponse:
    request_id: str
    action: Literal["approve", "dismiss"]
    user_actor: UserActor
    actor_ref: str
    ingress_id: str
    occurred_at: EvidenceInstant
    causal_id: str

    def __post_init__(self) -> None:
        if self.action not in ("approve", "dismiss"):
            raise ValueError("Unknown recovery response")
        if type(self.user_actor) is not UserActor:
            raise TypeError("Recovery response requires verified UserActor")
        for value in (self.request_id, self.actor_ref, self.ingress_id, self.causal_id):
            if type(value) is not str or not value:
                raise ValueError("Recovery response identity must be nonempty")
        parse_instant(self.occurred_at)


@dataclass(frozen=True, slots=True)
class ApprovedRecoveryDispatch:
    request_id: str
    user_actor: UserActor
    causal_id: str


@dataclass(frozen=True, slots=True)
class PendingRecoveryTransition:
    request: RecoveryConfirmationRequest
    proposal: RecoveryConfirmationProposal
    occurred_at: EvidenceInstant
    deadline_ns: int
    dispatch: ApprovedRecoveryDispatch | None = None
    actor_ref: str | None = None


@dataclass(frozen=True, slots=True)
class RecoveryConfirmationOccurrence:
    operation_id: str
    phase: Literal["opened", "closed"]
    request_id: str
    recovery_episode_id: str
    actuator_id: str
    controlled_channel: str
    subject: Location
    proposed_facets: tuple[tuple[str, str], ...]
    allowed_actions: tuple[str, ...]
    terminal_state: RecoveryRequestState | None
    expires_at: EvidenceInstant
    occurred_at: EvidenceInstant


def confirmation_occurrence(
    transition: PendingRecoveryTransition,
) -> RecoveryConfirmationOccurrence:
    """One stable operation per request phase for Layer 6 and Layer 8."""
    if type(transition) is not PendingRecoveryTransition:
        raise TypeError("Recovery occurrence needs a prepared transition")
    phase: Literal["opened", "closed"] = (
        "opened" if transition.request.state == "open" else "closed"
    )
    operation_id = sha256(
        b"recovery.confirmation.operation.v1:"
        + canonical_json_bytes([transition.request.request_id, phase])
    ).hexdigest()
    return RecoveryConfirmationOccurrence(
        operation_id,
        phase,
        transition.request.request_id,
        transition.request.recovery_episode_id,
        transition.proposal.actuator_id,
        transition.proposal.controlled_channel,
        transition.proposal.subject,
        transition.proposal.proposed_facets,
        ("approve", "dismiss") if phase == "opened" else (),
        None if phase == "opened" else transition.request.state,
        transition.request.expires_at,
        transition.occurred_at,
    )


class RecoveryConfirmationOwner:
    """One pending transition at a time; commit only after immediate checkpoint succeeds."""

    def __init__(self, *, run_id: str | None = None) -> None:
        if run_id is None:
            run_id = token_hex(32)
        if type(run_id) is not str or not run_id:
            raise ValueError("Recovery request run id must be nonempty")
        self._run_id = run_id
        self._sequence = 0
        self._requests: dict[str, PendingRecoveryTransition] = {}
        self._by_channel: dict[tuple[str, str], str] = {}
        self._current_run_ids: set[str] = set()
        self._pending: PendingRecoveryTransition | None = None

    def open_requests(self) -> tuple[RecoveryConfirmationRequest, ...]:
        return tuple(
            entry.request
            for entry in self._requests.values()
            if entry.request.state == "open" and entry.request.request_id in self._current_run_ids
        )

    def retry_pending(self) -> PendingRecoveryTransition | None:
        return self._pending

    def checkpoint_records(self) -> tuple[PendingRecoveryTransition, ...]:
        """Current audit view for persistence and diagnostics."""
        return tuple(self._requests.values())

    def begin_expiry(
        self,
        *,
        now: EvidenceInstant,
        monotonic_ns: int,
    ) -> PendingRecoveryTransition | None:
        """Expire one current-run request, independent of a Layer-5 evaluation."""
        if self._pending is not None:
            raise RuntimeError("Recovery confirmation transition pending checkpoint")
        parse_instant(now)
        if type(monotonic_ns) is not int or monotonic_ns < 0:
            raise ValueError("Recovery expiry needs monotonic time")
        for entry in self._requests.values():
            if (
                entry.request.state == "open"
                and entry.request.request_id in self._current_run_ids
                and monotonic_ns >= entry.deadline_ns
            ):
                return self._prepare(
                    replace(
                        entry,
                        request=replace(entry.request, state="expired"),
                        occurred_at=now,
                    )
                )
        return None

    def begin_restart_invalidation(
        self,
        *,
        now: EvidenceInstant,
    ) -> PendingRecoveryTransition | None:
        """Audit one pre-restart open request; old ids are never ingress-authorized."""
        if self._pending is not None:
            raise RuntimeError("Recovery confirmation transition pending checkpoint")
        parse_instant(now)
        for entry in self._requests.values():
            if (
                entry.request.state == "open"
                and entry.request.request_id not in self._current_run_ids
            ):
                return self._prepare(
                    replace(
                        entry,
                        request=replace(entry.request, state="invalidated"),
                        occurred_at=now,
                    )
                )
        return None

    def load_pre_restart(
        self,
        entries: tuple[PendingRecoveryTransition, ...],
    ) -> None:
        """Load checkpoint trace only; restored open entries cannot accept responses."""
        if self._requests or self._pending is not None:
            raise RuntimeError("Recovery confirmation owner already started")
        if type(entries) is not tuple:
            raise TypeError("Recovery checkpoint requests require a tuple")
        for entry in entries:
            if type(entry) is not PendingRecoveryTransition:
                raise TypeError("Recovery checkpoint request must be typed")
            request_id = entry.request.request_id
            if request_id in self._requests:
                raise ValueError("Duplicate recovery request in checkpoint")
            self._requests[request_id] = entry
            key = (entry.proposal.actuator_id, entry.proposal.controlled_channel)
            self._by_channel[key] = request_id

    def _prepare(self, transition: PendingRecoveryTransition) -> PendingRecoveryTransition:
        if self._pending is not None:
            raise RuntimeError("Recovery confirmation transition pending checkpoint")
        self._pending = transition
        return transition

    def begin_outcome(
        self,
        outcome: RecoveryConfirmationProposal | Literal["already_satisfied", "inadmissible"],
        *,
        generation_fingerprint: str,
        now: EvidenceInstant,
        monotonic_ns: int,
        channel: tuple[str, str] | None = None,
    ) -> PendingRecoveryTransition | None:
        if self._pending is not None:
            raise RuntimeError("Recovery confirmation transition pending checkpoint")
        parse_instant(now)
        if type(monotonic_ns) is not int or monotonic_ns < 0:
            raise ValueError("Recovery confirmation needs monotonic time")
        if type(generation_fingerprint) is not str or not generation_fingerprint:
            raise ValueError("Recovery confirmation needs generation identity")
        for entry in self._requests.values():
            if (
                entry.request.state == "open"
                and entry.request.request_id not in self._current_run_ids
            ):
                return self._prepare(
                    replace(
                        entry,
                        request=replace(entry.request, state="invalidated"),
                        occurred_at=now,
                    )
                )
        if isinstance(outcome, RecoveryConfirmationProposal):
            outcome.__post_init__()
            key = (outcome.actuator_id, outcome.controlled_channel)
        elif outcome in ("already_satisfied", "inadmissible") and channel is not None:
            key = channel
        else:
            raise ValueError("Terminal recovery outcome needs a channel")
        old_id = self._by_channel.get(key)
        old = self._requests.get(old_id) if old_id is not None else None
        if old is not None and old.request.state == "open":
            state: RecoveryRequestState
            matching = (
                isinstance(outcome, RecoveryConfirmationProposal)
                and outcome.recovery_episode_id == old.request.recovery_episode_id
                and outcome.proposal_fingerprint == old.request.proposal_fingerprint
                and generation_fingerprint == old.request.generation_fingerprint
            )
            if old.request.request_id not in self._current_run_ids:
                state = "invalidated"
            elif monotonic_ns >= old.deadline_ns:
                state = "expired"
            elif outcome == "already_satisfied":
                state = "cancelled"
            elif matching:
                return None
            else:
                state = "invalidated"
            return self._prepare(
                replace(old, request=replace(old.request, state=state), occurred_at=now)
            )
        if not isinstance(outcome, RecoveryConfirmationProposal):
            return None
        if old is not None and (
            old.request.request_id in self._current_run_ids
            and old.request.recovery_episode_id == outcome.recovery_episode_id
            and old.request.proposal_fingerprint == outcome.proposal_fingerprint
            and old.request.generation_fingerprint == generation_fingerprint
        ):
            return None
        expires = derive_instant(now, Window(86_400))
        if isinstance(expires, Unrepresentable):
            raise OverflowError("Recovery confirmation deadline cannot be represented")
        self._sequence += 1
        request_id = sha256(
            canonical_json_bytes(
                [
                    "recovery.confirmation.request.v1",
                    self._run_id,
                    self._sequence,
                ]
            )
        ).hexdigest()
        request = RecoveryConfirmationRequest(
            request_id,
            outcome.recovery_episode_id,
            outcome.controlled_channel,
            generation_fingerprint,
            outcome.proposal_fingerprint,
            now,
            expires,
            "open",
        )
        return self._prepare(
            PendingRecoveryTransition(
                request,
                outcome,
                now,
                monotonic_ns + _DAY_NS,
            )
        )

    def begin_response(
        self,
        response: VerifiedRecoveryResponse,
        fresh_proposal: RecoveryConfirmationProposal | Literal["already_satisfied", "inadmissible"],
        *,
        generation_fingerprint: str,
        now: EvidenceInstant,
        monotonic_ns: int,
        resident_recipient_exists: bool,
    ) -> PendingRecoveryTransition | Literal["awaiting_resident_answer"] | None:
        if self._pending is not None:
            raise RuntimeError("Recovery confirmation transition pending checkpoint")
        if type(response) is not VerifiedRecoveryResponse:
            raise TypeError("Only verified recovery responses are accepted")
        response.__post_init__()
        parse_instant(now)
        if type(monotonic_ns) is not int or monotonic_ns < 0:
            raise ValueError("Recovery response needs monotonic time")
        if type(resident_recipient_exists) is not bool:
            raise TypeError("Resident recipient presence must be boolean")
        old = self._requests.get(response.request_id)
        if (
            old is None
            or old.request.state != "open"
            or old.request.request_id not in self._current_run_ids
        ):
            return None
        if monotonic_ns >= old.deadline_ns:
            state: RecoveryRequestState = "expired"
        elif fresh_proposal == "already_satisfied":
            state = "cancelled"
        elif (
            not isinstance(fresh_proposal, RecoveryConfirmationProposal)
            or fresh_proposal.recovery_episode_id != old.request.recovery_episode_id
            or fresh_proposal.actuator_id != old.proposal.actuator_id
            or fresh_proposal.controlled_channel != old.proposal.controlled_channel
            or fresh_proposal.proposal_fingerprint != old.request.proposal_fingerprint
            or generation_fingerprint != old.request.generation_fingerprint
        ):
            state = "invalidated"
        elif response.user_actor.household_role == "resident":
            state = "approved" if response.action == "approve" else "dismissed"
        elif not response.user_actor.ha_admin:
            return None
        elif (
            resident_recipient_exists and monotonic_ns < old.deadline_ns - _DAY_NS + _ESCALATION_NS
        ):
            return "awaiting_resident_answer"
        else:
            state = "approved" if response.action == "approve" else "dismissed"
        dispatch = (
            ApprovedRecoveryDispatch(response.request_id, response.user_actor, response.causal_id)
            if state == "approved"
            else None
        )
        return self._prepare(
            replace(
                old,
                request=replace(old.request, state=state),
                occurred_at=now,
                dispatch=dispatch,
                actor_ref=response.actor_ref if state in ("approved", "dismissed") else None,
            )
        )

    def commit(self, transition: PendingRecoveryTransition) -> ApprovedRecoveryDispatch | None:
        """Publish only after the caller's durable checkpoint acknowledges this exact transition."""
        if transition is not self._pending:
            raise ValueError("Recovery confirmation transition is not pending")
        key = (transition.proposal.actuator_id, transition.proposal.controlled_channel)
        self._requests[transition.request.request_id] = transition
        self._by_channel[key] = transition.request.request_id
        if transition.request.state == "open":
            self._current_run_ids.add(transition.request.request_id)
        self._pending = None
        return transition.dispatch
