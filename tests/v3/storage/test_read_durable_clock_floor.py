"""Startup clock floor from committed cycle and observation boundaries."""

import sqlite3
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.startup import _prepare_startup_schema
from custom_components.heima.v3.contracts.instants import (
    EvidenceInstant,
    format_instant,
)
from custom_components.heima.v3.storage.read_durable_clock_floor import (
    read_durable_clock_floor,
    read_durable_cycle_id_floor,
)


def instant(offset: int) -> EvidenceInstant:
    return format_instant(
        datetime(2026, 10, 20, tzinfo=UTC) + timedelta(microseconds=offset)
    )


def prepared_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.execute("BEGIN")
    _prepare_startup_schema(connection)
    return connection


@pytest.mark.parametrize(
    "statement,parameters",
    [
        (
            "INSERT INTO cycle_commit_markers_v1 VALUES (?, ?, ?)",
            ("run", 1, instant(2)),
        ),
        ("INSERT INTO continuity_watermark_v1 VALUES (?, ?)", (1, instant(2))),
        (
            "INSERT INTO process_interruptions_v1 (start_at, open_slot) VALUES (?, 1)",
            (instant(2),),
        ),
        (
            (
                "INSERT INTO process_interruptions_v1 (start_at, closed_at, closed_cycle_id) "
                "VALUES (?, ?, 1)"
            ),
            (instant(1), instant(2)),
        ),
        (
            "INSERT INTO orderly_observation_stops_v1 VALUES (?, ?, ?, ?)",
            (1, "run", instant(2), 0),
        ),
        (
            "INSERT INTO clock_gap_boundaries_v1 VALUES (?, ?, ?, ?)",
            ("gap", "opening", instant(2), 1),
        ),
        (
            "INSERT INTO source_age_gap_boundaries_v1 VALUES (?, ?, ?, ?)",
            ("stream", "gap", "opening", instant(2)),
        ),
        (
            "INSERT INTO stream_queue_losses_v1 VALUES (?, ?, ?)",
            ("stream", instant(1), instant(2)),
        ),
        (
            "INSERT INTO global_queue_loss_epochs_v1 VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("epoch", instant(1), instant(2), instant(1), 1, 1, 1),
        ),
        (
            "INSERT INTO global_queue_loss_epochs_v1 VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("epoch", instant(1), instant(1), instant(2), 1, 1, 1),
        ),
        (
            "INSERT INTO global_queue_loss_closures_v1 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("epoch", 1, instant(2), 0, 0, "gen", 0, "fingerprint", "run", 0),
        ),
    ],
)
def test_each_durable_boundary_can_set_the_floor(statement, parameters):
    connection = prepared_connection()
    try:
        assert read_durable_clock_floor(connection) is None
        connection.execute(statement, parameters)
        assert read_durable_clock_floor(connection) == instant(2)
    finally:
        connection.close()


def test_floor_requires_transaction_and_rejects_corrupt_latest_boundary():
    connection = prepared_connection()
    try:
        connection.execute(
            "INSERT INTO cycle_commit_markers_v1 VALUES ('run', 1, 'invalid')"
        )
        with pytest.raises(ValueError, match="six fractional digits"):
            read_durable_clock_floor(connection)
        connection.rollback()
        with pytest.raises(RuntimeError, match="explicit transaction"):
            read_durable_clock_floor(connection)
    finally:
        connection.close()


def test_cycle_id_floor_follows_committed_markers_and_global_invalidation():
    connection = prepared_connection()
    try:
        assert read_durable_cycle_id_floor(connection) == 0
        connection.execute(
            "INSERT INTO cycle_commit_markers_v1 VALUES ('run', 7, ?)",
            (instant(1),),
        )
        assert read_durable_cycle_id_floor(connection) == 7
        connection.execute(
            "INSERT INTO global_queue_loss_epochs_v1 VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("epoch", instant(1), instant(1), instant(2), 9, 1, 1),
        )
        assert read_durable_cycle_id_floor(connection) == 9
        connection.rollback()
        with pytest.raises(RuntimeError, match="explicit transaction"):
            read_durable_cycle_id_floor(connection)
    finally:
        connection.close()


@settings(max_examples=40, deadline=None)
@given(
    st.lists(st.integers(min_value=0, max_value=10_000_000), min_size=1, max_size=20),
    st.integers(min_value=0, max_value=10_000_000),
)
def test_floor_is_never_below_any_committed_boundary(marker_offsets, watermark_offset):
    connection = prepared_connection()
    try:
        for cycle_id, offset in enumerate(marker_offsets, 1):
            connection.execute(
                "INSERT INTO cycle_commit_markers_v1 VALUES ('run', ?, ?)",
                (cycle_id, instant(offset)),
            )
        connection.execute(
            "INSERT INTO continuity_watermark_v1 VALUES (1, ?)",
            (instant(watermark_offset),),
        )
        floor = read_durable_clock_floor(connection)
        assert floor is not None
        assert all(floor >= instant(offset) for offset in marker_offsets)
        assert floor >= instant(watermark_offset)
        assert floor in {
            *(instant(offset) for offset in marker_offsets),
            instant(watermark_offset),
        }
    finally:
        connection.close()
