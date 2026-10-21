"""Declared time windows and irreversible pruning cutoffs define one floor."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.storage.retention_time_floors import (
    DEFAULT_RETENTION_SECONDS,
    effective_retention_floor,
    effective_retention_window,
)
from custom_components.heima.v3.storage.sqlite_retention_time_floors import (
    AdvanceTimePruningFloor,
    ReadRetentionTimeFloors,
    RetentionTypeWindow,
    prepare_retention_time_floor_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter

NOW = datetime(2026, 10, 21, tzinfo=UTC)


def at(days=0, micros=0):
    return format_instant(NOW + timedelta(days=days, microseconds=micros))


def owner(path):
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    writer.run(prepare_retention_time_floor_schema)
    return writer


def read(writer, requirements=()):
    return writer.run(
        ReadRetentionTimeFloors(at(), (RetentionTypeWindow("light.on", requirements),))
    )


def test_default_and_longer_requirement_set_effective_floor():
    assert effective_retention_window(()).seconds == DEFAULT_RETENTION_SECONDS
    assert effective_retention_floor(at(), (), None) == at(-14)
    assert effective_retention_floor(at(), (Window(30 * 86400),), None) == at(-30)
    assert effective_retention_floor(at(), (Window(60),), None) == at(-14)


def test_exact_decimal_duration_uses_microsecond_ceiling_of_subtraction():
    anchor = at(micros=1)
    # Exact 0.0000001 s leaves the floor at the same microsecond.
    assert effective_retention_floor(anchor, (Window(1_209_600.0000001),), None) == at(-14, 1)


def test_prior_pruning_floor_survives_a_later_longer_declaration(tmp_path):
    writer = owner(tmp_path / "retention.db")
    writer.run(AdvanceTimePruningFloor("light.on", at(-10)))
    assert read(writer, (Window(30 * 86400),)) == (("light.on", at(-10)),)
    writer.run(AdvanceTimePruningFloor("light.on", at(-20)))
    assert read(writer, (Window(30 * 86400),)) == (("light.on", at(-10)),)
    writer.run(AdvanceTimePruningFloor("light.on", at(-5)))
    assert read(writer) == (("light.on", at(-5)),)


def test_cutoff_after_read_time_and_duplicate_fact_type_fail_closed(tmp_path):
    writer = owner(tmp_path / "retention.db")
    writer.run(AdvanceTimePruningFloor("light.on", at(1)))
    with pytest.raises(ValueError, match="follows"):
        read(writer)
    with pytest.raises(ValueError, match="duplicate"):
        ReadRetentionTimeFloors(
            at(), (RetentionTypeWindow("light.on", ()), RetentionTypeWindow("light.on", ()))
        )


@seed(3145)
@settings(max_examples=30)
@given(st.integers(min_value=14, max_value=120), st.integers(min_value=1, max_value=13))
def test_property_longer_requirements_cannot_cross_prior_prune_floor(days, prior_days):
    with TemporaryDirectory() as directory:
        writer = owner(Path(directory) / "retention.db")
        writer.run(AdvanceTimePruningFloor("light.on", at(-prior_days)))
        assert read(writer, (Window(days * 86400),)) == (("light.on", at(-prior_days)),)
        writer.close()


def test_sql_requires_transaction(tmp_path):
    import sqlite3

    with sqlite3.connect(tmp_path / "retention.db", autocommit=True) as db:
        with pytest.raises(RuntimeError, match="explicit transaction"):
            prepare_retention_time_floor_schema(db)
        with pytest.raises(RuntimeError, match="explicit transaction"):
            AdvanceTimePruningFloor("light.on", at())(db)
        with pytest.raises(RuntimeError, match="explicit transaction"):
            ReadRetentionTimeFloors(at(), ())(db)
