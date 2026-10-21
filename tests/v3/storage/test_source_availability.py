"""Selected state transitions and source-age gaps limit historical coverage."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.history_intervals import HistoryInterval
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.observation_gaps import ObservationGap
from custom_components.heima.v3.runtime.queue_loss import LossStreamBinding
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder
from custom_components.heima.v3.storage.history_record_selection import (
    SelectedFact,
    SelectedHistoryStream,
)
from custom_components.heima.v3.storage.source_availability import assess_source_availability

START = datetime(2026, 10, 17, tzinfo=UTC)
BINDING = LossStreamBinding("light", "state", "light.on", Location("casa"))
EVENT = LossStreamBinding("pulse", "event", "light.pulse", Location("casa"))


def at(second: int) -> str:
    return format_instant(START + timedelta(seconds=second))


def selected(second: int, available: bool, ordinal: int = 1) -> SelectedFact:
    fact = build_house_fact(
        fact_type="light.on",
        value=available,
        where=Location("casa"),
        when=at(second),
        source=FactSource("sensor", "sensor.light", correlation_id=f"at-{second}"),
        confidence=1 if available else None,
        available=available,
    ).fact
    return SelectedFact(fact, AppendOrder(second, ordinal), "run")


def coverage(
    predecessor: SelectedFact | None,
    records: tuple[SelectedFact, ...] = (),
    *,
    start: int = 10,
    end: int = 20,
    include_end: bool = True,
    extra: tuple[ObservationGap, ...] = (),
    trusted: bool = True,
):
    return assess_source_availability(
        HistoryInterval(at(start), at(end), True, include_end),
        (SelectedHistoryStream(BINDING, predecessor, records),),
        extra,
        metadata_trustworthy=trusted,
    )


def test_unavailable_predecessor_stays_unavailable_until_first_available_transition():
    result = coverage(selected(5, False), (selected(15, True),))
    assert result.status == "incomplete"
    assert result.reasons == ("required_stream_unavailable",)
    assert result.first_incomplete_at == at(10)
    assert coverage(
        selected(5, True), (selected(15, False), selected(18, True))
    ).first_incomplete_at == at(15)


def test_missing_predecessor_and_untrusted_metadata_fail_closed_independently():
    missing = coverage(None, (selected(15, True),))
    assert missing.reasons == ("continuity_metadata_unknown",)
    assert missing.first_incomplete_at == at(10)
    untrusted = coverage(selected(5, True), trusted=False)
    assert untrusted.reasons == ("continuity_metadata_unknown",)
    assert coverage(selected(5, True)).status == "complete"


def test_source_age_gap_is_retained_even_when_facts_do_not_change():
    gap = ObservationGap(
        HistoryInterval(at(12), at(14), True, False), "required_stream_unavailable"
    )
    result = coverage(selected(5, True), extra=(gap,))
    assert result.reasons == ("required_stream_unavailable",)
    assert result.first_incomplete_at == at(12)


def test_exact_endpoint_and_same_instant_recovery():
    assert (
        coverage(selected(5, True), (selected(20, False),), include_end=False).status == "complete"
    )
    assert coverage(selected(5, True), (selected(20, False),)).first_incomplete_at == at(20)
    assert (
        coverage(selected(5, True), (selected(15, False, 1), selected(15, True, 2))).status
        == "complete"
    )


def test_event_stream_does_not_infer_availability_from_missing_event():
    result = assess_source_availability(
        HistoryInterval(at(10), at(20), True, True),
        (SelectedHistoryStream(EVENT, None, ()),),
        (),
        metadata_trustworthy=True,
    )
    assert result.status == "complete"


@seed(3145)
@settings(max_examples=30)
@given(st.integers(min_value=11, max_value=19), st.integers(min_value=1, max_value=5))
def test_property_first_unavailable_transition_sets_first_incomplete_instant(second, count):
    records = (selected(second, False),) + tuple(
        selected(second, False, ordinal) for ordinal in range(2, count + 1)
    )
    assert coverage(selected(5, True), records).first_incomplete_at == at(second)


def test_invalid_gap_reason_and_trust_are_rejected():
    wrong = ObservationGap(HistoryInterval(at(12), at(14), True, False), "queue_overflow")
    with pytest.raises(ValueError, match="unrelated"):
        coverage(selected(5, True), extra=(wrong,))
    with pytest.raises(TypeError, match="boolean"):
        coverage(selected(5, True), trusted=1)  # type: ignore[arg-type]
