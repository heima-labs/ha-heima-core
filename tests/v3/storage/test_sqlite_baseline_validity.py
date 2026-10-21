"""Real SQLite proof for per-key seed references after global invalidation."""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_commit import CycleCommitMarker
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_state import fact_identity_key
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.queue_loss import (
    advance_global_invalidation,
    open_global_loss,
)
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder
from custom_components.heima.v3.storage.sqlite_baseline_validity import (
    BaselineSeedWrite,
    baseline_seed_current,
    prepare_baseline_validity_schema,
)
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    CycleFactBatchWrite,
    prepare_cycle_batch_schema,
)
from custom_components.heima.v3.storage.sqlite_global_queue_loss import (
    GlobalEpochWrite,
    prepare_global_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter

START = datetime(2026, 10, 17, tzinfo=UTC)


def at(second):
    return format_instant(START + timedelta(seconds=second))


def marker():
    return open_global_loss(at(1), at(2), at(5), AppendOrder(5, 3))


def item(*, cycle=6, ordinal=1, when=10, kind="state", value="on", fact_type="signal"):
    fact = build_house_fact(
        fact_type=fact_type,
        value=value,
        where=Location("casa"),
        when=at(when),
        source=FactSource("sensor", "sensor.a", None, None, None, "heima", "origin"),
        confidence=1,
    ).fact
    return prepare_pending_fact(fact, AppendOrder(cycle, ordinal), kind)


def writer(path):
    owner = SQLiteTransactionWriter(path, busy_timeout_ms=0)

    def schema(connection):
        prepare_cycle_batch_schema(connection)
        prepare_global_queue_loss_schema(connection)
        prepare_baseline_validity_schema(connection)

    owner.run(schema)
    return owner


def persisted(path):
    with closing(sqlite3.connect(path, autocommit=True)) as connection:
        return tuple(connection.execute("SELECT * FROM state_baseline_seeds_v1"))


def persisted_history(path):
    with closing(sqlite3.connect(path, autocommit=True)) as connection:
        return tuple(
            connection.execute(
                "SELECT * FROM state_baseline_seed_history_v1 ORDER BY epoch_id, fact_type, where_key"
            )
        )


def current(owner, seed):
    return owner.run(
        lambda connection: baseline_seed_current(connection, fact_identity_key(seed.fact))
    )


def write_seed(owner, seed, *, expected=None, epoch_id="epoch"):
    operation = BaselineSeedWrite(epoch_id, marker() if expected is None else expected, "run", seed)
    batch = CycleFactBatchWrite(
        "run", CycleCommitMarker(seed.candidate.order.cycle_id, seed.fact.when), (seed,)
    )

    def transaction(connection):
        batch(connection)
        return operation(connection)

    return owner.run(transaction)


def test_seed_and_cycle_fact_commit_atomically_and_replay(tmp_path):
    path = tmp_path / "seed.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    seed = item()
    assert not current(owner, seed)
    assert write_seed(owner, seed) is True
    assert current(owner, seed)
    assert write_seed(owner, seed) is False
    owner.close()
    again = writer(path)
    assert current(again, seed)
    assert persisted(path) == (("signal", '["casa"]', "epoch", 5, 3, "run", 6, 1),)


def test_no_global_epoch_never_certifies_a_seed(tmp_path):
    owner = writer(tmp_path / "seed.db")
    assert not current(owner, item())


def test_seed_requires_exact_committed_state_fact(tmp_path):
    path = tmp_path / "seed.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    seed = item()
    operation = BaselineSeedWrite("epoch", marker(), "run", seed)
    with pytest.raises(ValueError, match="exact committed"):
        owner.run(operation)
    assert persisted(path) == ()
    owner = writer(path)
    owner.run(CycleFactBatchWrite("run", CycleCommitMarker(6, at(10)), (item(value="off"),)))
    with pytest.raises(ValueError, match="exact committed"):
        owner.run(operation)
    assert persisted(path) == ()


@pytest.mark.parametrize("cycle,ordinal,when", [(5, 3, 5), (5, 2, 5), (6, 1, 4)])
def test_seed_must_follow_invalidation_position_and_instant(cycle, ordinal, when):
    seed = item(cycle=cycle, ordinal=ordinal, when=when)
    with pytest.raises(ValueError, match="follow|predates"):
        BaselineSeedWrite("epoch", marker(), "run", seed)


def test_same_cycle_instant_is_valid_after_invalidation_ordinal(tmp_path):
    path = tmp_path / "seed.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    seed = item(cycle=5, ordinal=4, when=5)
    assert write_seed(owner, seed)
    assert current(owner, seed)


def test_event_cannot_seed_state_baseline():
    with pytest.raises(ValueError, match="state assertion"):
        BaselineSeedWrite("epoch", marker(), "run", item(kind="event"))


def test_seeds_are_independent_per_fact_identity(tmp_path):
    path = tmp_path / "seed.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    first = item(fact_type="first")
    second = item(cycle=7, when=15, fact_type="second")
    write_seed(owner, first)
    assert current(owner, first)
    assert not current(owner, second)
    write_seed(owner, second)
    assert current(owner, first) and current(owner, second)
    assert len(persisted(path)) == 2


def test_further_invalidation_makes_old_seed_noncurrent_until_new_ack(tmp_path):
    path = tmp_path / "seed.db"
    owner = writer(path)
    original = marker()
    owner.run(GlobalEpochWrite("epoch", original))
    first = item()
    write_seed(owner, first)
    assert current(owner, first)
    advanced = advance_global_invalidation(original, at(12), AppendOrder(7, 1))
    owner.run(GlobalEpochWrite("epoch", advanced))
    assert not current(owner, first)
    with pytest.raises(ValueError, match="stale"):
        owner.run(BaselineSeedWrite("epoch", original, "run", first))
    owner = writer(path)
    second = item(cycle=8, when=15, value="off")
    assert write_seed(owner, second, expected=advanced) is True
    assert current(owner, second)
    assert persisted(path)[0][-2:] == (8, 1)


def test_later_ack_cannot_be_rolled_back_by_old_seed(tmp_path):
    path = tmp_path / "seed.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    first = item()
    second = item(cycle=7, when=20, value="off")
    write_seed(owner, first)
    write_seed(owner, second)
    original = persisted(path)
    assert write_seed(owner, first) is False
    assert persisted(path) == original
    assert current(owner, second)


def test_first_historical_seed_survives_newer_seed_and_next_global_epoch(tmp_path):
    path = tmp_path / "historical-seeds.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    first = item(cycle=6, when=10)
    later = item(cycle=7, when=15, value="off")
    assert write_seed(owner, first)
    assert write_seed(owner, later)
    assert persisted(path)[0][-2:] == (7, 1)
    assert persisted_history(path) == (("epoch", "signal", '["casa"]', 5, 3, "run", 6, 1),)
    owner.run(
        lambda connection: connection.execute(
            "UPDATE global_queue_loss_epochs_v1 SET open_slot = NULL WHERE epoch_id = 'epoch'"
        ).close()
    )
    next_loss = open_global_loss(at(20), at(20), at(21), AppendOrder(8, 1))
    owner.run(GlobalEpochWrite("next", next_loss))
    next_seed = item(cycle=9, when=25, value="on")
    assert write_seed(owner, next_seed, expected=next_loss, epoch_id="next")
    assert current(owner, next_seed)
    assert persisted_history(path) == (
        ("epoch", "signal", '["casa"]', 5, 3, "run", 6, 1),
        ("next", "signal", '["casa"]', 8, 1, "run", 9, 1),
    )


def test_new_invalidation_replaces_first_seed_only_for_its_epoch(tmp_path):
    path = tmp_path / "advanced-history.db"
    owner = writer(path)
    original = marker()
    owner.run(GlobalEpochWrite("epoch", original))
    write_seed(owner, item(cycle=6, when=10))
    advanced = advance_global_invalidation(original, at(12), AppendOrder(7, 1))
    owner.run(GlobalEpochWrite("epoch", advanced))
    assert not current(owner, item(cycle=6, when=10))
    assert write_seed(owner, item(cycle=8, when=15, value="off"), expected=advanced)
    assert persisted_history(path) == (("epoch", "signal", '["casa"]', 7, 1, "run", 8, 1),)


def test_late_earlier_seed_moves_history_start_without_rolling_back_current(tmp_path):
    path = tmp_path / "late-history.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    first = item(cycle=6, when=10)
    later = item(cycle=7, when=15, value="off")
    assert write_seed(owner, later)
    assert write_seed(owner, first)
    assert persisted(path)[0][-2:] == (7, 1)
    assert persisted_history(path)[0][-2:] == (6, 1)


def test_historical_first_seed_rejects_equal_position_from_other_run(tmp_path):
    path = tmp_path / "historical-collision.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    first = item(cycle=6, when=10)
    later = item(cycle=7, when=15, value="off")
    write_seed(owner, first)
    write_seed(owner, later)

    def conflicting(connection):
        CycleFactBatchWrite("other", CycleCommitMarker(6, at(10)), (first,))(connection)
        BaselineSeedWrite("epoch", marker(), "other", first)(connection)

    with pytest.raises(ValueError, match="historical seed position"):
        owner.run(conflicting)
    assert persisted_history(path)[0][-3:] == ("run", 6, 1)


def test_same_seed_position_from_other_run_conflicts(tmp_path):
    path = tmp_path / "seed.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    seed = item()
    write_seed(owner, seed)
    original = persisted(path)

    def conflicting(connection):
        CycleFactBatchWrite("other", CycleCommitMarker(6, at(10)), (seed,))(connection)
        BaselineSeedWrite("epoch", marker(), "other", seed)(connection)

    with pytest.raises(ValueError, match="conflicting validity"):
        owner.run(conflicting)
    assert persisted(path) == original


def test_new_epoch_invalidates_old_key_and_requires_later_boundary(tmp_path):
    path = tmp_path / "seed.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    seed = item()
    write_seed(owner, seed)
    owner.run(
        lambda connection: connection.execute(
            "UPDATE global_queue_loss_epochs_v1 SET open_slot = NULL WHERE epoch_id = 'epoch'"
        ).close()
    )
    new = open_global_loss(at(20), at(20), at(21), AppendOrder(8, 1))
    owner.run(GlobalEpochWrite("next", new))
    assert not current(owner, seed)
    with pytest.raises(ValueError, match="stale"):
        owner.run(BaselineSeedWrite("epoch", marker(), "run", seed))


def test_new_epoch_cannot_regress_invalidation_order(tmp_path):
    path = tmp_path / "seed.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    owner.run(
        lambda connection: connection.execute(
            "UPDATE global_queue_loss_epochs_v1 SET open_slot = NULL WHERE epoch_id = 'epoch'"
        ).close()
    )
    old = open_global_loss(at(1), at(2), at(5), AppendOrder(5, 3))
    with pytest.raises(ValueError, match="follow every earlier"):
        owner.run(GlobalEpochWrite("next", old))


def test_read_rejects_seed_at_invalidation_position_even_if_metadata_is_corrupt(tmp_path):
    path = tmp_path / "seed.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    seed = item()
    write_seed(owner, seed)
    owner.run(
        lambda connection: connection.execute(
            """INSERT INTO cycle_facts_v1 VALUES ('run', 5, 3, 'state', ?)""",
            (seed.encoded,),
        ).close()
    )
    owner.run(
        lambda connection: connection.execute(
            "INSERT INTO cycle_commit_markers_v1 VALUES ('run', 5, ?)", (at(5),)
        ).close()
    )
    owner.run(
        lambda connection: connection.execute(
            "UPDATE state_baseline_seeds_v1 SET seed_cycle_id = 5, seed_ordinal = 3"
        ).close()
    )
    assert not current(owner, seed)


@pytest.mark.parametrize("column,value", [("first_lost_at", 6), ("last_lost_at", 0)])
def test_read_rejects_corrupt_durable_global_extent(tmp_path, column, value):
    path = tmp_path / "seed.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    seed = item()
    write_seed(owner, seed)
    owner.run(
        lambda connection: connection.execute(
            f"UPDATE global_queue_loss_epochs_v1 SET {column} = ?", (at(value),)
        ).close()
    )
    with pytest.raises(ValueError):
        current(owner, seed)


def test_failure_after_seed_rolls_back_cycle_and_validity(tmp_path):
    path = tmp_path / "seed.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", marker()))
    seed = item()
    operation = BaselineSeedWrite("epoch", marker(), "run", seed)

    def failing(connection):
        CycleFactBatchWrite("run", CycleCommitMarker(6, at(10)), (seed,))(connection)
        operation(connection)
        raise RuntimeError("later failure")

    with pytest.raises(RuntimeError, match="later failure"):
        owner.run(failing)
    assert persisted(path) == ()
    assert persisted_history(path) == ()
    with closing(sqlite3.connect(path, autocommit=True)) as connection:
        assert tuple(connection.execute("SELECT * FROM cycle_facts_v1")) == ()


@seed(3145)
@settings(max_examples=20, deadline=None)
@given(st.integers(min_value=6, max_value=30), st.integers(min_value=31, max_value=60))
def test_property_newer_seed_wins_and_old_replay_is_inert(first_cycle, second_cycle):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "seed.db"
        owner = writer(path)
        owner.run(GlobalEpochWrite("epoch", marker()))
        first = item(cycle=first_cycle, when=first_cycle + 10)
        second = item(cycle=second_cycle, when=second_cycle + 10, value="off")
        assert write_seed(owner, first)
        assert write_seed(owner, second)
        assert not write_seed(owner, first)
        assert persisted(path)[0][-2:] == (second_cycle, 1)
        assert persisted_history(path)[0][-2:] == (first_cycle, 1)
        owner.close()
