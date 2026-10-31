"""Authority decision table, condition independence and transition invariants."""

from dataclasses import replace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.runtime.reaction_authority import (
    ReactionAuthorityRequest,
    ReactionAuthorityState,
    ReactionIdentity,
    decide_reaction_authority,
    projected_mode,
)

WHEN = EvidenceInstant("2026-10-30T12:00:00.000000+00:00")
IDENTITY = ReactionIdentity("reaction-1", "generation-1", True)
INITIAL = ReactionAuthorityState(None, False, False, None)


def request(command="promote", **changes):
    return replace(
        ReactionAuthorityRequest(
            command,
            "operation-1",
            "correlation-1",
            "user-1",
            "reaction-1",
            "generation-1",
            None,
        ),
        **changes,
    )


@pytest.mark.parametrize(
    ("command", "current", "consent", "admin", "resident", "expected", "mode"),
    [
        (
            "promote",
            INITIAL,
            None,
            True,
            False,
            "applied",
            "authorized_awaiting_household_consent",
        ),
        (
            "promote",
            INITIAL,
            None,
            False,
            True,
            "actor_unauthorized",
            "notification_only",
        ),
        (
            "set_consent",
            ReactionAuthorityState("head", True, False, None),
            True,
            False,
            True,
            "applied",
            "automatic",
        ),
        (
            "set_consent",
            ReactionAuthorityState("head", True, False, None),
            True,
            True,
            False,
            "actor_unauthorized",
            "authorized_awaiting_household_consent",
        ),
        (
            "set_consent",
            ReactionAuthorityState("head", False, False, None),
            True,
            False,
            True,
            "validation_failed",
            "notification_only",
        ),
        (
            "disable",
            ReactionAuthorityState("head", True, True, "user-1"),
            None,
            True,
            False,
            "applied",
            "notification_only",
        ),
    ],
)
def test_decision_table(command, current, consent, admin, resident, expected, mode):
    result, transition = decide_reaction_authority(
        IDENTITY,
        current,
        request(
            command,
            household_consent=consent,
            expected_authority_transition_id=current.authority_transition_id,
        ),
        is_admin=admin,
        has_resident_consent_authority=resident,
        recorded_when=WHEN,
    )
    assert (
        result.outcome if expected == "applied" else result.rejection_codes[0]
    ) == expected
    state = (
        current
        if transition is None
        else ReactionAuthorityState(
            transition.authority_transition_id,
            transition.administrative_action_authorized,
            transition.household_consent,
            transition.consent_granted_by,
        )
    )
    assert projected_mode(IDENTITY, state) == mode


def test_exact_generation_and_head_preconditions_independently_reject():
    base = request()
    for stale in (
        replace(base, expected_configuration_generation_id="generation-0"),
        replace(base, expected_authority_transition_id="old-head"),
        replace(base, reaction_id="other-reaction"),
    ):
        result, transition = decide_reaction_authority(
            IDENTITY,
            INITIAL,
            stale,
            is_admin=True,
            has_resident_consent_authority=False,
            recorded_when=WHEN,
        )
        assert result.rejection_codes == ("stale_precondition",)
        assert transition is None


def test_consent_grant_conditions_independently_reject():
    current = ReactionAuthorityState("head", True, False, None)
    base = request(
        "set_consent", household_consent=True, expected_authority_transition_id="head"
    )
    variants = (
        (IDENTITY, current, base, False, "actor_unauthorized"),
        (
            IDENTITY,
            replace(current, administrative_action_authorized=False),
            base,
            True,
            "validation_failed",
        ),
        (
            replace(IDENTITY, requires_household_consent=False),
            replace(current, household_consent=None),
            base,
            True,
            "validation_failed",
        ),
        (
            IDENTITY,
            current,
            replace(base, household_consent=None),
            True,
            "validation_failed",
        ),
        (
            IDENTITY,
            replace(current, household_consent=True),
            base,
            True,
            "validation_failed",
        ),
    )
    for identity, state, command, resident, code in variants:
        result, transition = decide_reaction_authority(
            identity,
            state,
            command,
            is_admin=False,
            has_resident_consent_authority=resident,
            recorded_when=WHEN,
        )
        assert result.rejection_codes == (code,)
        assert transition is None


@given(st.text(min_size=1).filter(lambda value: value != "generation-1"))
def test_any_other_generation_cannot_authorize(other_generation):
    result, transition = decide_reaction_authority(
        IDENTITY,
        INITIAL,
        request(expected_configuration_generation_id=other_generation),
        is_admin=True,
        has_resident_consent_authority=False,
        recorded_when=WHEN,
    )
    assert result.rejection_codes == ("stale_precondition",)
    assert transition is None


def test_no_consent_descriptor_projects_automatic_from_admin_only():
    identity = replace(IDENTITY, requires_household_consent=False)
    current = ReactionAuthorityState(None, False, None, None)
    result, transition = decide_reaction_authority(
        identity,
        current,
        request(),
        is_admin=True,
        has_resident_consent_authority=False,
        recorded_when=WHEN,
    )
    assert result.outcome == "applied"
    assert transition is not None and transition.household_consent is None
    assert (
        projected_mode(
            identity,
            ReactionAuthorityState(
                transition.authority_transition_id, True, None, None
            ),
        )
        == "automatic"
    )


def test_rejections_have_exact_closed_result_shape():
    result, transition = decide_reaction_authority(
        None,
        INITIAL,
        request(),
        is_admin=True,
        has_resident_consent_authority=False,
        recorded_when=WHEN,
    )
    assert transition is None
    assert result.operation_id == "operation-1"
    assert result.command_id == "promote_reaction_automatic_action"
    assert result.outcome == "rejected"
    assert result.rejection_codes == ("target_not_found",)
    assert result.readiness_codes == ()
    assert result.resulting_ref is None
    bad, transition = decide_reaction_authority(
        IDENTITY,
        replace(INITIAL, household_consent=None),
        request(),
        is_admin=True,
        has_resident_consent_authority=False,
        recorded_when=WHEN,
    )
    assert bad.rejection_codes == ("validation_failed",)
    assert transition is None


def test_promote_and_disable_require_each_precondition_independently():
    enabled = ReactionAuthorityState("head", True, True, "resident-1")
    for current, command, consent in (
        (enabled, "promote", None),
        (INITIAL, "promote", True),
        (INITIAL, "disable", None),
        (enabled, "disable", True),
    ):
        result, transition = decide_reaction_authority(
            IDENTITY,
            current,
            request(
                command,
                expected_authority_transition_id=current.authority_transition_id,
                household_consent=consent,
            ),
            is_admin=True,
            has_resident_consent_authority=False,
            recorded_when=WHEN,
        )
        assert result.rejection_codes == ("validation_failed",)
        assert transition is None
    result, transition = decide_reaction_authority(
        IDENTITY,
        enabled,
        request("disable", expected_authority_transition_id="head"),
        is_admin=True,
        has_resident_consent_authority=False,
        recorded_when=WHEN,
    )
    assert result.operation_id == "operation-1"
    assert result.command_id == "disable_reaction_automatic_action"
    assert result.outcome == "applied"
    assert result.rejection_codes == result.readiness_codes == ()
    assert (
        transition is not None
        and result.resulting_ref == transition.authority_transition_id
    )
    assert transition.consent_granted_by == "resident-1"
    assert transition.household_consent is True
    assert transition.actor_ref == "user-1"
    assert transition.recorded_when == WHEN


@pytest.mark.parametrize("field", ["operation_id", "correlation_id", "actor_ref"])
def test_empty_command_identity_rejects(field):
    result, transition = decide_reaction_authority(
        IDENTITY,
        INITIAL,
        request(**{field: ""}),
        is_admin=True,
        has_resident_consent_authority=False,
        recorded_when=WHEN,
    )
    assert result.rejection_codes == ("validation_failed",)
    assert transition is None


def test_resident_revocation_clears_grant_attribution():
    current = ReactionAuthorityState("head", True, True, "resident-1")
    result, transition = decide_reaction_authority(
        IDENTITY,
        current,
        request(
            "set_consent",
            expected_authority_transition_id="head",
            household_consent=False,
        ),
        is_admin=False,
        has_resident_consent_authority=True,
        recorded_when=WHEN,
    )
    assert result.outcome == "applied"
    assert transition is not None
    assert transition.household_consent is False
    assert transition.consent_granted_by is None
    assert transition.administrative_action_authorized is True
