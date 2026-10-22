"""A4 recovery-confirmation identity, freshness and durability gate."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import UserActor
from custom_components.heima.v3.contracts.instants import (
    EvidenceInstant,
    format_instant,
)
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.response_ingress import VerifiedResponse
from custom_components.heima.v3.runtime.recovery_confirmation import (
    RecoveryConfirmationOwner,
    RecoveryConfirmationProposal,
    confirmation_occurrence,
)

START = EvidenceInstant("2026-10-22T12:00:00.000000+00:00")


def at(seconds: int) -> EvidenceInstant:
    return format_instant(datetime(2026, 10, 22, 12, tzinfo=UTC) + timedelta(seconds=seconds))


def proposal(fingerprint: str = "proposal-a") -> RecoveryConfirmationProposal:
    return RecoveryConfirmationProposal(
        "episode-a",
        "blind.a",
        "position",
        Location("room", room_id="living"),
        (("position", "0.5"),),
        fingerprint,
    )


def response(request_id: str, action: str, actor: UserActor) -> VerifiedResponse:
    return VerifiedResponse(
        request_id,
        "layer0.recovery_confirmation",
        action,
        actor,
        "ha-user",
        "ingress-a",
        at(1),
        "causal-a",
    )


def open_request(owner: RecoveryConfirmationOwner):
    pending = owner.begin_outcome(
        proposal(), generation_fingerprint="gen-a", now=START, monotonic_ns=0
    )
    assert pending is not None
    assert owner.open_requests() == ()
    owner.commit(pending)
    return owner.open_requests()[0]


def test_identical_proposal_reuses_id_without_renewing_deadline():
    owner = RecoveryConfirmationOwner(run_id="run-a")
    first = open_request(owner)
    assert (
        owner.begin_outcome(
            proposal(),
            generation_fingerprint="gen-a",
            now=at(20),
            monotonic_ns=20_000_000_000,
        )
        is None
    )
    assert owner.open_requests() == (first,)
    assert first.expires_at == at(86_400)


def test_changed_proposal_closes_old_before_new_request_opens():
    owner = RecoveryConfirmationOwner(run_id="run-a")
    first = open_request(owner)
    closing = owner.begin_outcome(
        proposal("proposal-b"),
        generation_fingerprint="gen-a",
        now=at(1),
        monotonic_ns=1,
    )
    assert closing is not None and closing.request.state == "invalidated"
    assert owner.open_requests() == (first,)
    owner.commit(closing)
    assert owner.open_requests() == ()
    next_open = owner.begin_outcome(
        proposal("proposal-b"),
        generation_fingerprint="gen-a",
        now=at(2),
        monotonic_ns=2,
    )
    assert next_open is not None
    owner.commit(next_open)
    assert owner.open_requests()[0].request_id != first.request_id


def test_approval_requires_matching_fresh_proposal_and_committed_transition():
    owner = RecoveryConfirmationOwner(run_id="run-a")
    first = open_request(owner)
    resident = UserActor("resident", False)
    pending = owner.begin_response(
        response(first.request_id, "approve", resident),
        proposal(),
        generation_fingerprint="gen-a",
        now=at(1),
        monotonic_ns=1,
        resident_recipient_exists=True,
    )
    assert pending is not None and pending.request.state == "approved"
    assert owner.open_requests() == (first,)
    dispatch = owner.commit(pending)
    assert dispatch is not None and dispatch.request_id == first.request_id
    assert (
        owner.begin_response(
            response(first.request_id, "approve", resident),
            proposal(),
            generation_fingerprint="gen-a",
            now=at(2),
            monotonic_ns=2,
            resident_recipient_exists=True,
        )
        is None
    )


def test_nonresident_admin_waits_two_hours_unless_no_resident_endpoint():
    owner = RecoveryConfirmationOwner(run_id="run-a")
    first = open_request(owner)
    admin = UserActor("none", True)
    assert (
        owner.begin_response(
            response(first.request_id, "approve", admin),
            proposal(),
            generation_fingerprint="gen-a",
            now=at(7199),
            monotonic_ns=7_199_000_000_000,
            resident_recipient_exists=True,
        )
        == "awaiting_resident_answer"
    )
    pending = owner.begin_response(
        response(first.request_id, "approve", admin),
        proposal(),
        generation_fingerprint="gen-a",
        now=at(7200),
        monotonic_ns=7_200_000_000_000,
        resident_recipient_exists=True,
    )
    assert pending is not None and pending != "awaiting_resident_answer"
    other = RecoveryConfirmationOwner(run_id="run-b")
    second = open_request(other)
    bypass = other.begin_response(
        response(second.request_id, "approve", admin),
        proposal(),
        generation_fingerprint="gen-a",
        now=at(1),
        monotonic_ns=1,
        resident_recipient_exists=False,
    )
    assert bypass is not None and bypass != "awaiting_resident_answer"


def test_monotonic_expiry_at_exact_24_hours_blocks_response():
    owner = RecoveryConfirmationOwner(run_id="run-a")
    first = open_request(owner)
    pending = owner.begin_response(
        response(first.request_id, "approve", UserActor("resident", False)),
        proposal(),
        generation_fingerprint="gen-a",
        now=at(86_400),
        monotonic_ns=86_400_000_000_000,
        resident_recipient_exists=True,
    )
    assert pending is not None and pending.request.state == "expired"
    assert owner.commit(pending) is None
    assert owner.open_requests() == ()
    assert (
        owner.begin_outcome(
            proposal(),
            generation_fingerprint="gen-a",
            now=at(86_401),
            monotonic_ns=86_401_000_000_000,
        )
        is None
    )


def test_deadline_expires_without_fresh_layer5_outcome():
    owner = RecoveryConfirmationOwner(run_id="run-a")
    first = open_request(owner)
    assert owner.begin_expiry(now=at(86_399), monotonic_ns=86_399_000_000_000) is None
    pending = owner.begin_expiry(now=at(86_400), monotonic_ns=86_400_000_000_000)
    assert pending is not None and pending.request.state == "expired"
    assert pending.request.request_id == first.request_id
    owner.commit(pending)
    assert owner.open_requests() == ()


def test_checkpoint_failure_retains_exact_pending_request_and_no_action():
    owner = RecoveryConfirmationOwner(run_id="run-a")
    pending = owner.begin_outcome(
        proposal(), generation_fingerprint="gen-a", now=START, monotonic_ns=0
    )
    assert pending is not None
    with pytest.raises(RuntimeError, match="pending"):
        owner.begin_outcome(
            proposal("changed"),
            generation_fingerprint="gen-a",
            now=at(1),
            monotonic_ns=1,
        )
    assert owner.open_requests() == ()
    assert owner.retry_pending() is pending
    owner.commit(pending)
    assert owner.open_requests()[0].request_id == pending.request.request_id


@pytest.mark.parametrize(
    ("outcome", "expected"),
    [("already_satisfied", "cancelled"), ("inadmissible", "invalidated")],
)
def test_terminal_layer5_outcomes_close_without_dispatch(outcome, expected):
    owner = RecoveryConfirmationOwner(run_id="run-a")
    first = open_request(owner)
    pending = owner.begin_outcome(
        outcome,
        channel=("blind.a", "position"),
        generation_fingerprint="gen-a",
        now=at(1),
        monotonic_ns=1,
    )
    assert pending is not None and pending.request.state == expected
    assert owner.commit(pending) is None
    assert owner.open_requests() == ()
    assert (
        owner.begin_response(
            response(first.request_id, "approve", UserActor("resident", False)),
            proposal(),
            generation_fingerprint="gen-a",
            now=at(2),
            monotonic_ns=2,
            resident_recipient_exists=True,
        )
        is None
    )


def test_dismissal_is_terminal_and_unchanged_proposal_does_not_reprompt():
    owner = RecoveryConfirmationOwner(run_id="run-a")
    first = open_request(owner)
    pending = owner.begin_response(
        response(first.request_id, "dismiss", UserActor("resident", False)),
        proposal(),
        generation_fingerprint="gen-a",
        now=at(1),
        monotonic_ns=1,
        resident_recipient_exists=True,
    )
    assert pending is not None and pending.request.state == "dismissed"
    assert owner.commit(pending) is None
    assert (
        owner.begin_outcome(
            proposal(),
            generation_fingerprint="gen-a",
            now=at(2),
            monotonic_ns=2,
        )
        is None
    )


def test_response_with_changed_fresh_proposal_invalidates_and_never_dispatches():
    owner = RecoveryConfirmationOwner(run_id="run-a")
    first = open_request(owner)
    pending = owner.begin_response(
        response(first.request_id, "approve", UserActor("resident", False)),
        proposal("changed"),
        generation_fingerprint="gen-a",
        now=at(1),
        monotonic_ns=1,
        resident_recipient_exists=True,
    )
    assert pending is not None and pending.request.state == "invalidated"
    assert owner.commit(pending) is None


def test_restart_never_reauthorizes_old_id_and_closes_before_replacement():
    first_owner = RecoveryConfirmationOwner(run_id="run-a")
    first = open_request(first_owner)
    saved = first_owner.checkpoint_records()[0]
    restarted = RecoveryConfirmationOwner(run_id="run-b")
    restarted.load_pre_restart((saved,))
    assert restarted.open_requests() == ()
    assert (
        restarted.begin_response(
            response(first.request_id, "approve", UserActor("resident", False)),
            proposal(),
            generation_fingerprint="gen-a",
            now=at(1),
            monotonic_ns=1,
            resident_recipient_exists=True,
        )
        is None
    )
    closing = restarted.begin_outcome(
        proposal(),
        generation_fingerprint="gen-a",
        now=at(1),
        monotonic_ns=1,
    )
    assert closing is not None and closing.request.state == "invalidated"
    restarted.commit(closing)
    opening = restarted.begin_outcome(
        proposal(),
        generation_fingerprint="gen-a",
        now=at(2),
        monotonic_ns=2,
    )
    assert opening is not None and opening.request.request_id != first.request_id


def test_occurrences_have_stable_per_phase_identity_and_closed_actions_empty():
    owner = RecoveryConfirmationOwner(run_id="run-a")
    opening = owner.begin_outcome(
        proposal(),
        generation_fingerprint="gen-a",
        now=START,
        monotonic_ns=0,
    )
    assert opening is not None
    opened = confirmation_occurrence(opening)
    assert opened == confirmation_occurrence(opening)
    assert opened.phase == "opened" and opened.allowed_actions == ("approve", "dismiss")
    owner.commit(opening)
    closing = owner.begin_outcome(
        "already_satisfied",
        channel=("blind.a", "position"),
        generation_fingerprint="gen-a",
        now=at(1),
        monotonic_ns=1,
    )
    assert closing is not None
    closed = confirmation_occurrence(closing)
    assert closed.phase == "closed" and closed.terminal_state == "cancelled"
    assert closed.allowed_actions == () and closed.operation_id != opened.operation_id


@settings(max_examples=40)
@given(st.integers(min_value=0, max_value=7199))
def test_admin_with_resident_endpoint_cannot_approve_before_escalation(second: int):
    owner = RecoveryConfirmationOwner(run_id="run-a")
    first = open_request(owner)
    result = owner.begin_response(
        response(first.request_id, "approve", UserActor("none", True)),
        proposal(),
        generation_fingerprint="gen-a",
        now=at(second),
        monotonic_ns=second * 1_000_000_000,
        resident_recipient_exists=True,
    )
    assert result == "awaiting_resident_answer"
