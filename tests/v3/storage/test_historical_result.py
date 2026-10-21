"""One historical result combines retained facts and independent coverage limits."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.history_intervals import HistoryInterval
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.observation import ObservationCoverage
from custom_components.heima.v3.contracts.observation_gaps import ObservationGap
from custom_components.heima.v3.runtime.queue_loss import LossStreamBinding
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder
from custom_components.heima.v3.storage.historical_result import assemble_historical_result
from custom_components.heima.v3.storage.history_record_selection import (
    SelectedFact,
    SelectedHistoryStream,
)
from custom_components.heima.v3.storage.sqlite_retention_markers import EarlyPruningEvidence
from custom_components.heima.v3.storage.sqlite_source_age_gaps import SourceAgeGapEvidence

START = datetime(2026, 10, 17, tzinfo=UTC)
STATE = LossStreamBinding("state", "state", "light.on", Location("casa"))
EVENT = LossStreamBinding("event", "event", "light.pulse", Location("casa"))
COMPLETE = ObservationCoverage("complete", (), None)
REQUEST = HistoryInterval(
    format_instant(START + timedelta(seconds=10)),
    format_instant(START + timedelta(seconds=20)),
    True,
    True,
)


def at(second):
    return format_instant(START + timedelta(seconds=second))


def fact(second, ordinal, *, event=False, available=True, value=None):
    built = build_house_fact(
        fact_type="light.pulse" if event else "light.on",
        value=second if value is None else value,
        where=Location("casa"),
        when=at(second),
        source=FactSource("sensor", "sensor.light", correlation_id=f"cycle-{second}"),
        confidence=1 if available else None,
        available=available,
    ).fact
    return SelectedFact(built, AppendOrder(second, ordinal), "run")


def assemble(
    selected=None,
    *,
    floor=at(0),
    marker=None,
    source_gaps=(),
    source_trusted=True,
    process=COMPLETE,
    continuity=COMPLETE,
    clock=COMPLETE,
    ordinary=COMPLETE,
    global_=COMPLETE,
):
    if selected is None:
        selected = (
            SelectedHistoryStream(STATE, fact(5, 1), (fact(15, 1),)),
            SelectedHistoryStream(EVENT, None, (fact(12, 1, event=True),)),
        )
    return assemble_historical_result(
        REQUEST,
        (STATE, EVENT),
        selected,
        (("light.on", floor), ("light.pulse", floor)),
        EarlyPruningEvidence((("state", marker), ("event", None)), True),
        SourceAgeGapEvidence(source_gaps, source_trusted),
        process=process,
        continuity=continuity,
        clock=clock,
        ordinary_queue=ordinary,
        global_queue=global_,
    )


def test_complete_result_includes_state_predecessor_and_ordered_event_changes():
    result = assemble()
    assert [row.when for row in result.records] == [at(5), at(12), at(15)]
    assert result.retention_coverage == "complete"
    assert result.observation_coverage == COMPLETE


def test_retention_and_observation_are_independent():
    clock = ObservationCoverage("incomplete", ("clock_discontinuity",), at(14))
    result = assemble(marker=at(5), clock=clock)
    assert result.retention_coverage == "truncated"
    assert result.observation_coverage == clock
    assert assemble(floor=at(11)).retention_coverage == "truncated"


def test_coverage_combines_process_global_queue_and_source_age_without_loss():
    process = ObservationCoverage("incomplete", ("process_interruption",), at(13))
    global_ = ObservationCoverage("incomplete", ("queue_overflow",), at(12))
    gap = ObservationGap(
        HistoryInterval(at(11), at(14), True, False), "required_stream_unavailable"
    )
    result = assemble(process=process, global_=global_, source_gaps=(gap,))
    assert result.observation_coverage.reasons == (
        "process_interruption",
        "queue_overflow",
        "required_stream_unavailable",
    )
    assert result.observation_coverage.first_incomplete_at == at(11)


def test_missing_predecessor_and_untrusted_source_fail_closed():
    selected = (
        SelectedHistoryStream(STATE, None, (fact(15, 1),)),
        SelectedHistoryStream(EVENT, None, ()),
    )
    result = assemble(selected, source_trusted=False)
    assert result.retention_coverage == "truncated"
    assert result.observation_coverage.reasons == ("continuity_metadata_unknown",)
    assert result.observation_coverage.first_incomplete_at == REQUEST.start


def test_newer_unavailable_predecessor_is_not_skipped():
    selected = (
        SelectedHistoryStream(STATE, fact(10, 2, available=False), (fact(15, 1),)),
        SelectedHistoryStream(EVENT, None, ()),
    )
    result = assemble(selected)
    assert result.records[0].how.available is False
    assert result.observation_coverage.reasons == ("required_stream_unavailable",)
    assert result.observation_coverage.first_incomplete_at == at(10)


@seed(3145)
@settings(max_examples=20)
@given(st.integers(min_value=1, max_value=6))
def test_property_equal_instant_records_keep_append_order(count):
    selected = (
        SelectedHistoryStream(
            STATE,
            fact(5, 1),
            tuple(fact(15, ordinal, value=ordinal) for ordinal in range(1, count + 1)),
        ),
        SelectedHistoryStream(EVENT, None, ()),
    )
    result = assemble(selected)
    assert [row.value for row in result.records[1:]] == list(range(1, count + 1))


def test_required_stream_identity_cannot_be_silently_omitted():
    with pytest.raises(ValueError, match="required streams"):
        assemble((SelectedHistoryStream(STATE, fact(5, 1), ()),))
