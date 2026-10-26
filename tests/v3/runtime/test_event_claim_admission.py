"""CA4-159 exact event append guard and producer diagnostic aggregation."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import format_instant, parse_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.event_claim_admission import (
    EventClaimAdmission,
    ProducerDiagnosticLedger,
)
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    compose_fact_producers,
)

NOW = format_instant(datetime(2026, 10, 26, 8, 0, tzinfo=UTC))
ROOM = Location("room", room_id="kitchen")
OTHER = Location("room", room_id="bedroom")
OWNER = "layer0.manual_control_ingress"


def _guard():
    producers = compose_fact_producers(
        type_claims=(),
        state_claims=(),
        event_declarations=(EventProducerDeclaration("actuator.manual_control", ROOM, OWNER),),
        room_ids=frozenset(("kitchen", "bedroom")),
        zone_ids=frozenset(),
    )
    diagnostics = ProducerDiagnosticLedger()
    return EventClaimAdmission(producers, diagnostics), diagnostics


def test_declared_exact_event_owner_admits_without_diagnostic():
    guard, diagnostics = _guard()
    assert guard.check(fact_type="actuator.manual_control", where=ROOM, producer_id=OWNER, when=NOW)
    assert diagnostics.snapshot() == {}


@pytest.mark.parametrize(
    "fact_type,where,producer_id",
    [
        ("actuator.manual_control", OTHER, OWNER),
        ("actuator.manual_control", ROOM, "other"),
        ("manual_hold.lifecycle", ROOM, OWNER),
    ],
)
def test_undeclared_key_or_owner_rejected_and_diagnosed(fact_type, where, producer_id):
    guard, diagnostics = _guard()
    assert not guard.check(fact_type=fact_type, where=where, producer_id=producer_id, when=NOW)
    entry = diagnostics.snapshot()[(producer_id, "event_claim_violation")]
    assert entry.count == 1
    assert len(entry.offending_ref) == 64
    assert entry.last_at == NOW


def test_repeats_increment_same_key_and_snapshot_is_read_only():
    guard, diagnostics = _guard()
    first = diagnostics.snapshot()
    for offset in (0, 1, 2):
        assert not guard.check(
            fact_type="actuator.manual_control",
            where=OTHER,
            producer_id=OWNER,
            when=format_instant(parse_instant(NOW) + timedelta(seconds=offset)),
        )
    entry = diagnostics.snapshot()[(OWNER, "event_claim_violation")]
    assert entry.count == 3
    assert entry.last_at == format_instant(parse_instant(NOW) + timedelta(seconds=2))
    assert first == {}
    with pytest.raises(TypeError):
        diagnostics.snapshot()[(OWNER, "event_claim_violation")] = entry


def test_invalid_shape_rejected_before_diagnostic_mutation():
    guard, diagnostics = _guard()
    with pytest.raises(TypeError):
        guard.check(
            fact_type="actuator.manual_control", where="kitchen", producer_id=OWNER, when=NOW
        )
    with pytest.raises(ValueError):
        guard.check(fact_type="actuator.manual_control", where=ROOM, producer_id="", when=NOW)
    assert diagnostics.snapshot() == {}


@settings(max_examples=30, derandomize=True)
@given(
    st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=15).filter(
        lambda value: value != "kitchen"
    )
)
def test_other_registered_or_unregistered_room_never_inherits_claim(room_id):
    guard, _ = _guard()
    assert not guard.check(
        fact_type="actuator.manual_control",
        where=Location("room", room_id=room_id),
        producer_id=OWNER,
        when=NOW,
    )
