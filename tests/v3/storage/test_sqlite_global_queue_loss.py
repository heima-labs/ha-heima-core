"""Real SQLite checks for one durable open global overflow epoch."""

import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.runtime.queue_loss import (
    GlobalQueueLoss,
    advance_global_invalidation,
    extend_global_loss,
    open_global_loss,
)
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder
from custom_components.heima.v3.storage.sqlite_global_queue_loss import (
    GlobalEpochWrite,
    prepare_global_queue_loss_schema,
    read_open_global_epoch,
)
from custom_components.heima.v3.storage.sqlite_transactions import (
    SQLiteTransactionWriter,
)

START = datetime(2026, 10, 16, tzinfo=UTC)


def at(second):
    return format_instant(START + timedelta(seconds=second))


def marker():
    return open_global_loss(at(1), at(2), at(5), AppendOrder(5, 3))


def writer(path):
    owner = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    owner.run(prepare_global_queue_loss_schema)
    return owner


def rows(path):
    with closing(sqlite3.connect(path, autocommit=True)) as connection:
        return tuple(
            connection.execute(
                "SELECT * FROM global_queue_loss_epochs_v1 ORDER BY epoch_id"
            )
        )


def test_open_replay_and_restart_keep_one_durable_epoch(tmp_path):
    path = tmp_path / "v3.db"
    owner = writer(path)
    operation = GlobalEpochWrite("epoch", marker())
    assert owner.run(operation) is True
    assert owner.run(operation) is False
    owner.close()
    again = writer(path)
    assert again.run(operation) is False
    assert rows(path) == (("epoch", at(1), at(2), at(5), 5, 3, 1),)
    again.close()


def test_open_epoch_reader_preserves_distinct_loss_and_invalidation_instants(tmp_path):
    path = tmp_path / "v3.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    owner.close()
    with sqlite3.connect(path) as connection:
        connection.execute("BEGIN")
        assert read_open_global_epoch(connection) == ("epoch", marker())


def test_extent_extension_does_not_advance_invalidation(tmp_path):
    path = tmp_path / "v3.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    extended = extend_global_loss(marker(), at(0), at(8))
    assert owner.run(GlobalEpochWrite("epoch", extended)) is True
    assert rows(path) == (("epoch", at(0), at(8), at(5), 5, 3, 1),)


@pytest.mark.parametrize(
    "updated,expected",
    [
        (
            lambda value: advance_global_invalidation(value, at(5), AppendOrder(5, 4)),
            (5, 4, at(5)),
        ),
        (
            lambda value: advance_global_invalidation(value, at(6), AppendOrder(5, 4)),
            (5, 4, at(6)),
        ),
        (
            lambda value: advance_global_invalidation(value, at(9), AppendOrder(6, 1)),
            (6, 1, at(9)),
        ),
    ],
)
def test_invalidation_advances_with_append_position(tmp_path, updated, expected):
    path = tmp_path / "v3.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    assert owner.run(GlobalEpochWrite("epoch", updated(marker()))) is True
    row = rows(path)[0]
    assert (row[4], row[5], row[3]) == expected


def test_new_invalidation_may_equal_last_known_lost_instant(tmp_path):
    path = tmp_path / "v3.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    extended = extend_global_loss(marker(), at(1), at(7))
    advanced = advance_global_invalidation(extended, at(7), AppendOrder(6, 1))
    assert owner.run(GlobalEpochWrite("epoch", advanced)) is True
    assert rows(path) == (("epoch", at(1), at(7), at(7), 6, 1, 1),)


@pytest.mark.parametrize(
    "candidate,error",
    [
        (lambda value: replace(value, first_lost_at=at(2)), "regress"),
        (lambda value: replace(value, last_lost_at=at(1)), "regress"),
        (lambda value: replace(value, invalidation_order=AppendOrder(5, 2)), "regress"),
        (lambda value: replace(value, invalidated_at=at(6)), "one instant"),
        (
            lambda value: replace(
                value, invalidation_order=AppendOrder(5, 4), invalidated_at=at(4)
            ),
            "One cycle",
        ),
        (
            lambda value: replace(value, invalidation_order=AppendOrder(6, 1)),
            "later instant",
        ),
        (
            lambda value: replace(
                value, last_lost_at=at(7), invalidation_order=AppendOrder(5, 4)
            ),
            "predate",
        ),
    ],
)
def test_changed_epoch_decision_table_rejects_invalid_transition(
    tmp_path, candidate, error
):
    path = tmp_path / "v3.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    original = rows(path)
    with pytest.raises(ValueError, match=error):
        owner.run(GlobalEpochWrite("epoch", candidate(marker())))
    assert rows(path) == original


def test_second_epoch_fails_without_changing_first_and_rolls_back_batch(tmp_path):
    path = tmp_path / "v3.db"
    owner = writer(path)
    original = GlobalEpochWrite("one", marker())
    owner.run(original)
    with pytest.raises(ValueError, match="Another global epoch"):
        owner.run(GlobalEpochWrite("two", marker()))
    assert rows(path) == (("one", at(1), at(2), at(5), 5, 3, 1),)
    fresh = writer(path)

    def batch(connection):
        GlobalEpochWrite("one", extend_global_loss(marker(), at(0), at(3)))(connection)
        GlobalEpochWrite("two", marker())(connection)

    with pytest.raises(ValueError, match="Another global epoch"):
        fresh.run(batch)
    assert rows(path) == (("one", at(1), at(2), at(5), 5, 3, 1),)


def test_closed_slot_is_never_reopened_by_replay(tmp_path):
    path = tmp_path / "v3.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("one", marker()))
    # Storage-only fixture for a future proof-bearing closure transaction.
    owner.run(
        lambda connection: connection.execute(
            "UPDATE global_queue_loss_epochs_v1 SET open_slot = NULL WHERE epoch_id = 'one'"
        ).close()
    )
    with pytest.raises(ValueError, match="closed"):
        owner.run(GlobalEpochWrite("one", marker()))
    again = writer(path)
    later = open_global_loss(at(8), at(8), at(9), AppendOrder(6, 1))
    assert again.run(GlobalEpochWrite("two", later)) is True
    assert rows(path) == (
        ("one", at(1), at(2), at(5), 5, 3, None),
        ("two", at(8), at(8), at(9), 6, 1, 1),
    )
    with pytest.raises(ValueError, match="Another global epoch"):
        again.run(GlobalEpochWrite("one", marker()))


def test_new_epoch_after_closed_slot_can_advance_within_same_cycle(tmp_path):
    path = tmp_path / "v3.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("one", marker()))
    owner.run(
        lambda connection: connection.execute(
            "UPDATE global_queue_loss_epochs_v1 SET open_slot = NULL WHERE epoch_id = 'one'"
        ).close()
    )
    later = open_global_loss(at(5), at(5), at(5), AppendOrder(5, 4))
    assert owner.run(GlobalEpochWrite("two", later))
    assert rows(path)[-1][-3:] == (5, 4, 1)


@pytest.mark.parametrize(
    "column,bad_value",
    [
        ("invalidated_at", "bad"),
        ("last_lost_at", "0000-00-00T00:00:00.000000+00:00"),
    ],
)
def test_corrupted_durable_epoch_cannot_be_used_as_an_extension_base(
    tmp_path, column, bad_value
):
    path = tmp_path / "v3.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    owner.run(
        lambda connection: connection.execute(
            f"UPDATE global_queue_loss_epochs_v1 SET {column} = ? WHERE epoch_id = 'epoch'",
            (bad_value,),
        ).close()
    )
    original = rows(path)
    with pytest.raises(ValueError):
        owner.run(GlobalEpochWrite("epoch", extend_global_loss(marker(), at(0), at(3))))
    assert rows(path) == original


def test_empty_and_oversized_epoch_ids_fail_before_sql(tmp_path):
    for value in ("", "x" * 9000):
        with pytest.raises(ValueError):
            GlobalEpochWrite(value, marker())
    path = tmp_path / "v3.db"
    owner = writer(path)
    with (
        closing(sqlite3.connect(path, autocommit=True)) as connection,
        pytest.raises(RuntimeError, match="explicit transaction"),
    ):
        GlobalEpochWrite("epoch", marker())(connection)
    assert rows(path) == ()
    owner.close()


@settings(max_examples=30, deadline=None)
@given(st.integers(min_value=0, max_value=4), st.integers(min_value=5, max_value=100))
def test_property_monotonic_extent_and_exact_replay(first, last):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "v3.db"
        owner = writer(path)
        owner.run(GlobalEpochWrite("epoch", marker()))
        widened: GlobalQueueLoss = extend_global_loss(marker(), at(first), at(last))
        operation = GlobalEpochWrite("epoch", widened)
        assert owner.run(operation) is (first < 1 or last > 2)
        assert owner.run(operation) is False
        assert rows(path) == (("epoch", at(min(first, 1)), at(last), at(5), 5, 3, 1),)
        owner.close()
