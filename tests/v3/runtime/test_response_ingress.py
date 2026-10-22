"""Generic Layer-0 response admission before an owner sees an answer."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import UserActor
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.response_ingress import (
    ResponseRequestDeclaration,
    VerifiedResponse,
)
from custom_components.heima.v3.runtime.response_ingress import ResponseIngress

WHEN = EvidenceInstant("2026-10-22T12:00:00.000000+00:00")


def declaration():
    return ResponseRequestDeclaration(
        "request-a",
        "layer0.recovery_confirmation",
        frozenset({"approve", "dismiss"}),
        frozenset({"resident", "admin"}),
        WHEN,
    )


def ingress(role="resident", admin=False):
    return ResponseIngress(lambda user_id: UserActor(role, admin) if user_id == "ha-user" else None)


def receive(owner, *, action="approve", report="report-a", user="ha-user", monotonic_ns=0):
    return owner.receive(
        request_id="request-a",
        action=action,
        ha_user_id=user,
        report_id=report,
        received_at=WHEN,
        monotonic_ns=monotonic_ns,
    )


def test_declaration_accepts_verified_resident_then_deduplicates_and_withdraws():
    owner = ingress()
    assert receive(owner) == "unknown_request"
    owner.declare(declaration(), monotonic_deadline_ns=86_400_000_000_000)
    first = receive(owner)
    assert isinstance(first, VerifiedResponse)
    assert first.owner_id == "layer0.recovery_confirmation"
    assert first.actor == UserActor("resident", False)
    assert first.actor_ref == "ha-user"
    assert receive(owner) == "duplicate"
    owner.withdraw("request-a")
    assert receive(owner, report="report-b") == "unknown_request"
    with pytest.raises(ValueError, match="cannot reopen"):
        owner.declare(declaration(), monotonic_deadline_ns=86_400_000_000_000)


@pytest.mark.parametrize(
    ("role", "admin", "user", "action", "expected"),
    [
        ("resident", False, "missing", "approve", "unauthenticated"),
        ("guest", False, "ha-user", "approve", "unauthorized_actor"),
        ("none", True, "ha-user", "approve", "accepted"),
        ("resident", False, "ha-user", "other", "unknown_action"),
    ],
)
def test_role_and_action_admission(role, admin, user, action, expected):
    owner = ingress(role, admin)
    owner.declare(declaration(), monotonic_deadline_ns=86_400_000_000_000)
    result = receive(owner, user=user, action=action)
    assert isinstance(result, VerifiedResponse) if expected == "accepted" else result == expected


def test_exact_monotonic_expiry_blocks_answer_and_declaration_cannot_renew():
    owner = ingress()
    owner.declare(declaration(), monotonic_deadline_ns=100)
    assert isinstance(receive(owner, monotonic_ns=99), VerifiedResponse)
    assert receive(owner, report="report-b", monotonic_ns=100) == "expired"
    with pytest.raises(ValueError, match="cannot change"):
        owner.declare(declaration(), monotonic_deadline_ns=200)


@settings(max_examples=40)
@given(st.integers(min_value=0, max_value=99))
def test_fresh_distinct_report_before_deadline_gets_new_ingress_identity(monotonic_ns):
    owner = ingress()
    owner.declare(declaration(), monotonic_deadline_ns=100)
    first = receive(owner, monotonic_ns=monotonic_ns)
    second = receive(owner, report="report-b", monotonic_ns=monotonic_ns)
    assert isinstance(first, VerifiedResponse) and isinstance(second, VerifiedResponse)
    assert first.ingress_id != second.ingress_id
    assert first.correlation_id != second.correlation_id
