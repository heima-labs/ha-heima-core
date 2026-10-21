"""Retention proof stays independent of observation gaps."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.history_intervals import HistoryInterval
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.queue_loss import LossStreamBinding
from custom_components.heima.v3.storage.retention_coverage import (
    RetentionStreamEvidence,
    assess_retention_coverage,
)

START = datetime(2026, 10, 17, tzinfo=UTC)
STATE_A = LossStreamBinding("state.a", "state", "signal", Location("room", room_id="a"))
STATE_B = LossStreamBinding("state.b", "state", "signal", Location("room", room_id="b"))
EVENT = LossStreamBinding("event", "event", "signal.event", Location("casa"))


def at(second):
    return format_instant(START + timedelta(seconds=second))


def request(start=10, end=20):
    return HistoryInterval(at(start), at(end), True, True)


def evidence(binding=STATE_A, *, floor=0, pruned=None, predecessor=5):
    return RetentionStreamEvidence(
        binding,
        None if floor is None else at(floor),
        None if pruned is None else at(pruned),
        None if predecessor is None or binding.kind == "event" else at(predecessor),
    )


def result(*streams, start=10, trustworthy=True):
    return assess_retention_coverage(
        request(start), tuple(streams), metadata_trustworthy=trustworthy
    )


def test_event_time_floor_and_early_marker_boundaries():
    assert result(evidence(EVENT, floor=10)) == "complete"
    assert result(evidence(EVENT, floor=11)) == "truncated"
    assert result(evidence(EVENT, floor=None)) == "truncated"
    assert result(evidence(EVENT, pruned=9)) == "complete"
    assert result(evidence(EVENT, pruned=10)) == "truncated"
    assert result(evidence(EVENT, pruned=11)) == "truncated"


def test_state_needs_predecessor_and_early_pruning_before_it():
    assert result(evidence(predecessor=5)) == "complete"
    assert result(evidence(predecessor=None)) == "truncated"
    assert result(evidence(predecessor=11)) == "truncated"
    assert result(evidence(predecessor=10)) == "complete"
    assert result(evidence(predecessor=5, pruned=4)) == "complete"
    assert result(evidence(predecessor=5, pruned=5)) == "truncated"
    assert result(evidence(predecessor=5, pruned=6)) == "truncated"


def test_multi_stream_retention_is_independent_and_conjunctive():
    assert result(evidence(STATE_A), evidence(STATE_B), evidence(EVENT)) == "complete"
    assert (
        result(evidence(STATE_A), evidence(STATE_B, predecessor=None), evidence(EVENT))
        == "truncated"
    )
    assert result(evidence(STATE_A), evidence(EVENT, pruned=10)) == "truncated"
    assert result(evidence(STATE_A), trustworthy=False) == "truncated"
    assert result() == "complete"


@seed(3145)
@settings(max_examples=60)
@given(st.integers(min_value=1, max_value=9), st.integers(min_value=10, max_value=20))
def test_property_moving_early_marker_after_a_valid_state_predecessor_truncates(
    predecessor, marker
):
    assert result(evidence(predecessor=predecessor, pruned=predecessor - 1)) == "complete"
    assert result(evidence(predecessor=predecessor, pruned=marker)) == "truncated"


@pytest.mark.parametrize("kind", ["state", "event"])
def test_event_predecessor_is_forbidden_and_malformed_evidence_fails(kind):
    binding = STATE_A if kind == "state" else EVENT
    with pytest.raises(ValueError):
        RetentionStreamEvidence(binding, "bad", None, None)
    if kind == "event":
        with pytest.raises(ValueError, match="no predecessor"):
            RetentionStreamEvidence(binding, at(0), None, at(5))
