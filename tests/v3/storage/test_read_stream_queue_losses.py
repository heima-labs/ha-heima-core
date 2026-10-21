"""A3 durable per-stream overflow coverage from real SQLite metadata."""

from contextlib import closing
from datetime import timedelta
from pathlib import Path
from sqlite3 import connect
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.history_intervals import HistoryInterval
from custom_components.heima.v3.contracts.instants import format_instant, parse_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.observation import ObservationCoverage
from custom_components.heima.v3.runtime.queue_loss import LossStreamBinding, StreamQueueLoss
from custom_components.heima.v3.storage.read_stream_queue_losses import (
    ReadStreamQueueLossCoverage,
)
from custom_components.heima.v3.storage.sqlite_queue_loss import LossBindingWrite, StreamLossWrite
from tests.v3.storage.test_sqlite_queue_loss import writer

BASE = "2026-10-20T10:00:00.000000+00:00"


def instant(microseconds):
    return format_instant(parse_instant(BASE) + timedelta(microseconds=microseconds))


LIGHT = LossStreamBinding("light", "event", "manual_hold.lifecycle", Location("room", room_id="a"))
HVAC = LossStreamBinding("hvac", "event", "manual_hold.lifecycle", Location("room", room_id="b"))


def request(first=0, last=10, *, include_start=True, include_end=True):
    return HistoryInterval(instant(first), instant(last), include_start, include_end)


def read(db, interval, required=(LIGHT,), pending_ack=True):
    return db.run(ReadStreamQueueLossCoverage(interval, required, pending_ack))


@pytest.mark.parametrize(
    "interval,required,pending_ack,expected",
    [
        (request(), (LIGHT,), True, "queue_overflow"),
        (request(), (HVAC,), True, "complete"),
        (request(), (LIGHT, HVAC), True, "queue_overflow"),
        (request(), (LIGHT,), False, "continuity_metadata_unknown"),
        (request(5, 5, include_start=False), (LIGHT,), True, "complete"),
        (request(0, 5, include_end=False), (LIGHT,), True, "complete"),
        (request(5, 10, include_start=False), (LIGHT,), True, "complete"),
        (request(5, 5), (LIGHT,), True, "queue_overflow"),
    ],
)
def test_stream_selection_pending_ack_and_endpoints(
    tmp_path, interval, required, pending_ack, expected
):
    db = writer(tmp_path / "loss.db")
    try:
        db.run(LossBindingWrite((LIGHT, HVAC)))
        db.run(StreamLossWrite((StreamQueueLoss("light", instant(5), instant(5)),)))
        result = read(db, interval, required, pending_ack)
        if expected == "complete":
            assert result == ObservationCoverage("complete", (), None)
        elif expected == "continuity_metadata_unknown":
            assert result == ObservationCoverage(
                "incomplete", ("continuity_metadata_unknown", "queue_overflow"), interval.start
            )
        else:
            assert result == ObservationCoverage("incomplete", ("queue_overflow",), instant(5))
    finally:
        db.close()


@pytest.mark.parametrize("defect", ["missing_binding", "changed_binding", "malformed_loss"])
def test_durable_identity_or_interval_corruption_fails_closed(tmp_path, defect):
    path = tmp_path / "corrupt.db"
    db = writer(path)
    try:
        if defect != "missing_binding":
            db.run(LossBindingWrite((LIGHT,)))
        if defect == "changed_binding":
            with closing(connect(path, autocommit=True)) as connection:
                connection.execute(
                    "UPDATE loss_stream_bindings_v1 SET fact_type = 'other' WHERE stream_ref = 'light'"
                )
        if defect == "malformed_loss":
            with closing(connect(path, autocommit=True)) as connection:
                connection.execute(
                    "INSERT INTO stream_queue_losses_v1 VALUES ('light', 'bad', 'bad')"
                )
        result = read(db, request())
        assert result == ObservationCoverage("incomplete", ("continuity_metadata_unknown",), BASE)
    finally:
        db.close()


def test_overlapping_durable_extensions_are_union_for_coverage(tmp_path):
    db = writer(tmp_path / "extension.db")
    try:
        db.run(LossBindingWrite((LIGHT,)))
        db.run(
            StreamLossWrite(
                (
                    StreamQueueLoss("light", instant(2), instant(3)),
                    StreamQueueLoss("light", instant(2), instant(8)),
                )
            )
        )
        assert read(db, request(6, 7)) == ObservationCoverage(
            "incomplete", ("queue_overflow",), instant(6)
        )
    finally:
        db.close()


def test_read_requires_transaction(tmp_path):
    with closing(connect(tmp_path / "plain.db", autocommit=True)) as connection:
        with pytest.raises(RuntimeError, match="transaction"):
            ReadStreamQueueLossCoverage(request(), (LIGHT,), True)(connection)


@seed(3145)
@settings(max_examples=35)
@given(
    st.integers(min_value=0, max_value=20),
    st.integers(min_value=0, max_value=20),
    st.integers(min_value=0, max_value=20),
)
def test_generated_single_loss_intersects_only_its_required_stream(first, last, point):
    low, high = sorted((first, last))
    with TemporaryDirectory() as directory:
        db = writer(Path(directory) / "generated.db")
        try:
            db.run(LossBindingWrite((LIGHT, HVAC)))
            db.run(StreamLossWrite((StreamQueueLoss("light", instant(low), instant(high)),)))
            light = read(db, request(point, point), (LIGHT,))
            hvac = read(db, request(point, point), (HVAC,))
            assert (light.status == "incomplete") is (low <= point <= high)
            assert hvac == ObservationCoverage("complete", (), None)
        finally:
            db.close()
