"""Durable clock-boundary rows restrict process observation coverage."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.history_intervals import HistoryInterval
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.storage.read_clock_gap_coverage import ReadClockGapCoverage
from custom_components.heima.v3.storage.sqlite_clock_gaps import (
    ClockGapBoundaryWrite,
    prepare_clock_gap_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter

START = datetime(2026, 10, 17, tzinfo=UTC)


def at(second):
    return format_instant(START + timedelta(seconds=second))


def writer(path):
    owner = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    owner.run(prepare_clock_gap_schema)
    return owner


def opening(owner, *, gap_id="gap", when=10, included=True):
    owner.run(ClockGapBoundaryWrite(gap_id, "opening", at(when), included))


def closing(owner, *, gap_id="gap", when=20, included=False):
    owner.run(ClockGapBoundaryWrite(gap_id, "closing", at(when), included))


def read(owner, start, end, *, acknowledged=True, include_end=True, include_start=True):
    return owner.run(
        ReadClockGapCoverage(
            HistoryInterval(at(start), at(end), include_start, include_end), acknowledged
        )
    )


def test_open_clock_gap_extends_through_request_and_pending_is_unknown(tmp_path):
    owner = writer(tmp_path / "clock.db")
    opening(owner)
    assert read(owner, 5, 9).status == "complete"
    assert read(owner, 5, 20).first_incomplete_at == at(10)
    assert read(owner, 15, 25).first_incomplete_at == at(15)
    assert read(owner, 15, 25).reasons == ("clock_discontinuity",)
    assert read(owner, 15, 25, acknowledged=False).reasons == (
        "clock_discontinuity",
        "continuity_metadata_unknown",
    )


def test_closed_clock_gap_boundary_and_independent_ids(tmp_path):
    owner = writer(tmp_path / "clock.db")
    opening(owner)
    closing(owner)
    assert read(owner, 9, 10, include_end=False).status == "complete"
    assert read(owner, 10, 10).reasons == ("clock_discontinuity",)
    assert read(owner, 19, 20, include_start=True).reasons == ("clock_discontinuity",)
    assert read(owner, 20, 25).status == "complete"
    opening(owner, gap_id="later", when=25)
    assert read(owner, 20, 25).reasons == ("clock_discontinuity",)
    assert read(owner, 20, 25, include_end=False).status == "complete"


def test_missing_opening_or_reversed_boundary_is_unknown(tmp_path):
    owner = writer(tmp_path / "clock.db")
    closing(owner)
    assert read(owner, 25, 30).reasons == ("continuity_metadata_unknown",)
    opening(owner, when=21)
    assert read(owner, 25, 30).reasons == ("continuity_metadata_unknown",)


def test_malformed_stored_opening_is_unknown_even_outside_request(tmp_path):
    owner = writer(tmp_path / "clock.db")
    opening(owner)
    owner.run(
        lambda connection: connection.execute("UPDATE clock_gap_boundaries_v1 SET when_utc = 'bad'")
    )
    assert read(owner, 25, 30).reasons == ("continuity_metadata_unknown",)


def test_future_opening_at_excluded_request_end_is_irrelevant(tmp_path):
    owner = writer(tmp_path / "clock.db")
    opening(owner, when=20)
    assert read(owner, 10, 20, include_end=False).status == "complete"
    assert read(owner, 10, 20).reasons == ("clock_discontinuity",)


@seed(3145)
@settings(max_examples=25)
@given(st.integers(min_value=11, max_value=50), st.integers(min_value=1, max_value=9))
def test_closed_gap_never_affects_points_after_its_end(end, before):
    with TemporaryDirectory() as directory:
        owner = writer(Path(directory) / "clock.db")
        opening(owner, when=10)
        closing(owner, when=end)
        assert read(owner, before, before).status == "complete"
        assert read(owner, 10, 10).reasons == ("clock_discontinuity",)
        assert read(owner, end, end).status == "complete"
        owner.close()


def test_read_requires_transaction(tmp_path):
    import sqlite3

    with sqlite3.connect(tmp_path / "clock.db", autocommit=True) as connection:
        with pytest.raises(RuntimeError, match="explicit transaction"):
            ReadClockGapCoverage(HistoryInterval(at(1), at(2), True, True), True)(connection)
