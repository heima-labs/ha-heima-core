"""An accounted durable watermark bounds claims of complete observation."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.history_intervals import HistoryInterval
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.observation import ObservationCoverage
from custom_components.heima.v3.storage.read_continuity_watermark import (
    ReadContinuityWatermarkCoverage,
)
from custom_components.heima.v3.storage.sqlite_continuity_watermark import (
    prepare_continuity_watermark_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter

START = datetime(2026, 10, 17, tzinfo=UTC)


def at(second):
    return format_instant(START + timedelta(seconds=second))


REQUEST = HistoryInterval(at(10), at(20), True, True)
UNKNOWN = ObservationCoverage("incomplete", ("continuity_metadata_unknown",), at(10))
COMPLETE = ObservationCoverage("complete", (), None)


def writer(path):
    owner = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    owner.run(prepare_continuity_watermark_schema)
    return owner


def put(owner, value):
    owner.run(
        lambda db: db.execute(
            "INSERT INTO continuity_watermark_v1 (slot, observed_at) VALUES (1, ?) "
            "ON CONFLICT(slot) DO UPDATE SET observed_at = excluded.observed_at",
            (value,),
        )
    )


def test_missing_lagging_and_pending_watermark_are_unknown(tmp_path):
    owner = writer(tmp_path / "history.db")
    read = ReadContinuityWatermarkCoverage(REQUEST, True)
    assert owner.run(read) == UNKNOWN
    put(owner, at(19))
    assert owner.run(read) == UNKNOWN
    put(owner, at(20))
    assert owner.run(read) == COMPLETE
    assert owner.run(ReadContinuityWatermarkCoverage(REQUEST, False)) == UNKNOWN


def test_malformed_stored_watermark_is_unknown(tmp_path):
    owner = writer(tmp_path / "history.db")
    put(owner, "bad")
    assert owner.run(ReadContinuityWatermarkCoverage(REQUEST, True)) == UNKNOWN


@seed(3145)
@settings(max_examples=20)
@given(st.integers(min_value=0, max_value=30))
def test_property_complete_only_through_durable_accounted_instant(second):
    with TemporaryDirectory() as directory:
        owner = writer(Path(directory) / "history.db")
        put(owner, at(second))
        result = owner.run(ReadContinuityWatermarkCoverage(REQUEST, True))
        assert result == (COMPLETE if second >= 20 else UNKNOWN)


def test_reader_requires_transaction_and_boolean_proof(tmp_path):
    owner = writer(tmp_path / "history.db")
    with pytest.raises(RuntimeError, match="explicit transaction"):
        ReadContinuityWatermarkCoverage(REQUEST, True)(owner._connection)
    with pytest.raises(TypeError, match="boolean"):
        ReadContinuityWatermarkCoverage(REQUEST, 1)
