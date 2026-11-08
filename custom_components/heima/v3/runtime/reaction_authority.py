"""Pure current-generation authority decisions for configured Reactions."""

from dataclasses import dataclass
from hashlib import sha256
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.instants import EvidenceInstant

type AuthorityCommand = Literal["promote", "set_consent", "disable"]
COMMAND_IDS = {
    "promote": "promote_reaction_automatic_action",
    "set_consent": "set_reaction_household_consent",
    "disable": "disable_reaction_automatic_action",
}
type GovernanceOutcome = Literal["applied", "idempotent_replay", "rejected"]
type GovernanceRejection = Literal[
    "actor_unauthorized",
    "stale_precondition",
    "operation_id_conflict",
    "target_not_found",
    "validation_failed",
    "consent_disposition_incomplete",
]
type ReactionMode = Literal[
    "notification_only",
    "authorized_awaiting_household_consent",
    "automatic",
    "configuration_invalid",
]


@dataclass(frozen=True, slots=True)
class ReactionIdentity:
    reaction_id: str
    configuration_generation_id: str
    requires_household_consent: bool


@dataclass(frozen=True, slots=True)
class ReactionAuthorityState:
    authority_transition_id: str | None
    administrative_action_authorized: bool
    household_consent: bool | None
    consent_granted_by: str | None


INITIAL_AUTHORITY = ReactionAuthorityState(None, False, False, None)


@dataclass(frozen=True, slots=True)
class ReactionAuthorityRequest:
    command: AuthorityCommand
    operation_id: str
    correlation_id: str
    actor_ref: str
    reaction_id: str
    expected_configuration_generation_id: str
    expected_authority_transition_id: str | None
    household_consent: bool | None = None


@dataclass(frozen=True, slots=True)
class ConsentAuthorityRequest:
    operation_id: str
    correlation_id: str
    actor_ref: str
    expected_authority_generation_id: str | None
    person_ids: tuple[str, ...]
    dispositions: tuple[
        tuple[str, str, Literal["retain_current_consent", "revoke_current_consent"]],
        ...,
    ]


@dataclass(frozen=True, slots=True)
class GovernanceCommandResult:
    operation_id: str
    command_id: str
    outcome: GovernanceOutcome
    rejection_codes: tuple[GovernanceRejection, ...]
    readiness_codes: tuple[str, ...]
    resulting_ref: str | None


@dataclass(frozen=True, slots=True)
class ReactionAuthorityTransition:
    authority_transition_id: str
    reaction_id: str
    configuration_generation_id: str
    administrative_action_authorized: bool
    household_consent: bool | None
    consent_granted_by: str | None
    actor_ref: str
    recorded_when: EvidenceInstant


@dataclass(frozen=True, slots=True)
class FrozenReactionAuthorityView:
    active_modes: tuple[tuple[str, str, ReactionMode], ...]
    layer5_generation_fingerprint: str
    fingerprint: str


def freeze_reaction_authority(
    current: tuple[tuple[ReactionIdentity, ReactionAuthorityState], ...],
    layer5_generation_fingerprint: str,
    invalidated_ids: frozenset[str] = frozenset(),
) -> FrozenReactionAuthorityView:
    """Project current committed configuration and authority into one immutable view."""
    if not layer5_generation_fingerprint:
        raise ValueError("Authority view needs a Layer-5 generation")
    entries = tuple(
        sorted(
            (
                identity.reaction_id,
                identity.configuration_generation_id,
                "configuration_invalid"
                if identity.reaction_id in invalidated_ids
                else projected_mode(identity, state),
            )
            for identity, state in current
        )
    )
    if len({entry[0] for entry in entries}) != len(entries):
        raise ValueError("Authority view has duplicate Reaction ids")
    return FrozenReactionAuthorityView(
        entries,
        layer5_generation_fingerprint,
        sha256(canonical_json_bytes((entries, layer5_generation_fingerprint))).hexdigest(),
    )


def projected_mode(identity: ReactionIdentity, authority: ReactionAuthorityState) -> ReactionMode:
    """Require both frozen descriptor consent and current authority gates."""
    if not authority.administrative_action_authorized:
        return "notification_only"
    if identity.requires_household_consent and not authority.household_consent:
        return "authorized_awaiting_household_consent"
    return "automatic"


def _rejected(
    request: ReactionAuthorityRequest, code: GovernanceRejection
) -> GovernanceCommandResult:
    return GovernanceCommandResult(
        request.operation_id,
        COMMAND_IDS[request.command],
        "rejected",
        (code,),
        (),
        None,
    )


def decide_reaction_authority(
    identity: ReactionIdentity | None,
    current: ReactionAuthorityState,
    request: ReactionAuthorityRequest,
    *,
    is_admin: bool,
    has_resident_consent_authority: bool,
    recorded_when: EvidenceInstant,
) -> tuple[GovernanceCommandResult, ReactionAuthorityTransition | None]:
    """Validate role, exact generation/head and monotone authority transition."""
    if request.command == "set_consent":
        if not has_resident_consent_authority:
            return _rejected(request, "actor_unauthorized"), None
    elif not is_admin:
        return _rejected(request, "actor_unauthorized"), None
    if identity is None:
        return _rejected(request, "target_not_found"), None
    if identity.requires_household_consent != (current.household_consent is not None):
        return _rejected(request, "validation_failed"), None
    if (
        request.reaction_id != identity.reaction_id
        or request.expected_configuration_generation_id != identity.configuration_generation_id
        or request.expected_authority_transition_id != current.authority_transition_id
    ):
        return _rejected(request, "stale_precondition"), None
    if not request.operation_id or not request.correlation_id or not request.actor_ref:
        return _rejected(request, "validation_failed"), None
    authorized = current.administrative_action_authorized
    consent = current.household_consent
    granted_by = current.consent_granted_by
    if request.command == "promote":
        if authorized or request.household_consent is not None:
            return _rejected(request, "validation_failed"), None
        authorized = True
    elif request.command == "disable":
        if not authorized or request.household_consent is not None:
            return _rejected(request, "validation_failed"), None
        authorized = False
    else:
        requested = request.household_consent
        if not identity.requires_household_consent or requested is None or requested == consent:
            return _rejected(request, "validation_failed"), None
        if requested and not authorized:
            return _rejected(request, "validation_failed"), None
        consent = requested
        granted_by = request.actor_ref if requested else None
    transition_id = (
        "reaction-authority-"
        + sha256(
            canonical_json_bytes(
                (
                    request.operation_id,
                    request.reaction_id,
                    identity.configuration_generation_id,
                )
            )
        ).hexdigest()
    )
    transition = ReactionAuthorityTransition(
        transition_id,
        identity.reaction_id,
        identity.configuration_generation_id,
        authorized,
        consent,
        granted_by,
        request.actor_ref,
        recorded_when,
    )
    return (
        GovernanceCommandResult(
            request.operation_id,
            COMMAND_IDS[request.command],
            "applied",
            (),
            (),
            transition_id,
        ),
        transition,
    )
