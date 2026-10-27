"""Ordinary time pruning keeps each latest state and advances its cutoff atomically."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_commit import CycleCommitMarker
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.queue_loss import LossStreamBinding
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder
from custom_components.heima.v3.storage.retained_fact_inventory import read_retained_facts
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    CycleFactBatchWrite,
    prepare_cycle_batch_schema,
)
from custom_components.heima.v3.storage.sqlite_queue_loss import (
    LossBindingWrite,
    prepare_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_retention_time_floors import (
    ReadRetentionTimeFloors,
    RetentionTypeWindow,
    prepare_retention_time_floor_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.time_pruning import PruneExpiredFacts

START = datetime(2026, 9, 1, tzinfo=UTC)
CASA = Location("casa")
ROOM = Location("room", room_id="study")
BINDINGS = (
    LossStreamBinding("state.house", "state", "light.on", CASA),
    LossStreamBinding("state.room", "state", "light.on", ROOM),
    LossStreamBinding("event.house", "event", "light.pulse", CASA),
)


def at(day):
    return format_instant(START + timedelta(days=day))


def owner(path):
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    writer.run(
        lambda db: (
            prepare_cycle_batch_schema(db),
            prepare_queue_loss_schema(db),
            prepare_retention_time_floor_schema(db),
        )
    )
    writer.run(LossBindingWrite(BINDINGS))
    return writer


def append(writer, cycle, kind, fact_type, where, value):
    fact = build_house_fact(
        fact_type=fact_type,
        value=value,
        where=where,
        when=at(cycle),
        source=FactSource("sensor", "sensor.light", correlation_id=f"cycle-{cycle}"),
        confidence=1,
    ).fact
    item = prepare_pending_fact(fact, AppendOrder(cycle, 1), kind)
    writer.run(CycleFactBatchWrite("run", CycleCommitMarker(cycle, at(cycle)), (item,)))


def prune(writer, day=30):
    return writer.run(
        PruneExpiredFacts(
            at(day),
            (RetentionTypeWindow("light.on", ()), RetentionTypeWindow("light.pulse", ())),
            lambda _type, value: value,
        )
    )


def rows(writer):
    return writer.run(
        lambda db: tuple(db.execute("SELECT cycle_id, kind FROM cycle_facts_v1 ORDER BY cycle_id"))
    )


def test_retention_inventory_accepts_fact_before_completion_and_rejects_future_fact(tmp_path):
    writer = owner(tmp_path / "multi-instant-retention.db")
    fact = build_house_fact(
        fact_type="light.on",
        value=True,
        where=CASA,
        when=at(1),
        source=FactSource("sensor", "sensor.light", correlation_id="cycle-1"),
        confidence=1,
    ).fact
    item = prepare_pending_fact(fact, AppendOrder(1, 1), "state")
    writer.run(CycleFactBatchWrite("run", CycleCommitMarker(1, at(2)), (item,)))
    assert [
        row.fact.when
        for row in writer.run(
            lambda db: read_retained_facts(db, "light.on", lambda _type, value: value)
        )
    ] == [at(1)]
    writer.run(
        lambda db: db.execute(
            "UPDATE cycle_commit_markers_v1 SET completed_at = ?", (at(0),)
        ).close()
    )
    with pytest.raises(ValueError, match="cycle marker"):
        writer.run(lambda db: read_retained_facts(db, "light.on", lambda _type, value: value))


def test_time_prunes_superseded_state_and_old_event_but_protects_stable_state(tmp_path):
    writer = owner(tmp_path / "retention.db")
    append(writer, 1, "state", "light.on", CASA, True)
    append(writer, 2, "state", "light.on", ROOM, True)
    append(writer, 3, "event", "light.pulse", CASA, "old")
    append(writer, 20, "state", "light.on", CASA, False)
    append(writer, 21, "event", "light.pulse", CASA, "new")
    assert prune(writer).deleted_by_type == (("light.on", 1), ("light.pulse", 1))
    assert rows(writer) == ((2, "state"), (20, "state"), (21, "event"))
    assert writer.run(
        lambda db: tuple(
            db.execute(
                "SELECT fact_type, last_cutoff FROM fact_type_time_pruning_v1 ORDER BY fact_type"
            )
        )
    ) == (("light.on", at(16)), ("light.pulse", at(16)))
    floors = writer.run(
        ReadRetentionTimeFloors(
            at(30), (RetentionTypeWindow("light.on", ()), RetentionTypeWindow("light.pulse", ()))
        )
    )
    assert floors == (("light.on", at(16)), ("light.pulse", at(16)))


def test_no_deletion_leaves_no_irreversible_cutoff(tmp_path):
    writer = owner(tmp_path / "retention.db")
    append(writer, 1, "state", "light.on", CASA, True)
    assert prune(writer).deleted_by_type == (("light.on", 0), ("light.pulse", 0))
    assert rows(writer) == ((1, "state"),)
    assert writer.run(lambda db: tuple(db.execute("SELECT * FROM fact_type_time_pruning_v1"))) == ()


def test_same_instant_latest_append_is_protected(tmp_path):
    writer = owner(tmp_path / "retention.db")
    facts = tuple(
        prepare_pending_fact(
            build_house_fact(
                fact_type="light.on",
                value=value,
                where=CASA,
                when=at(1),
                source=FactSource("sensor", "sensor.light", correlation_id="cycle-1"),
                confidence=1,
            ).fact,
            AppendOrder(1, ordinal),
            "state",
        )
        for ordinal, value in ((1, True), (2, False))
    )
    writer.run(CycleFactBatchWrite("run", CycleCommitMarker(1, at(1)), facts))
    assert prune(writer).deleted_by_type == (("light.on", 1), ("light.pulse", 0))
    assert writer.run(lambda db: tuple(db.execute("SELECT ordinal FROM cycle_facts_v1"))) == ((2,),)


def test_conflicting_kind_fails_closed_before_any_deletion(tmp_path):
    writer = owner(tmp_path / "retention.db")
    append(writer, 1, "state", "light.on", CASA, True)
    append(writer, 20, "state", "light.on", CASA, False)
    writer.run(lambda db: db.execute("UPDATE cycle_facts_v1 SET kind = 'event' WHERE cycle_id = 1"))
    with pytest.raises(ValueError, match="mismatched fact kind"):
        prune(writer)


def test_transaction_required(tmp_path):
    import sqlite3

    with sqlite3.connect(tmp_path / "retention.db", autocommit=True) as db:
        with pytest.raises(RuntimeError, match="explicit transaction"):
            PruneExpiredFacts(at(30), (), lambda _, value: value)(db)


@seed(3145)
@settings(max_examples=20)
@given(st.integers(min_value=1, max_value=5))
def test_property_only_latest_old_state_survives(count):
    with TemporaryDirectory() as directory:
        writer = owner(Path(directory) / "retention.db")
        for cycle in range(1, count + 1):
            append(writer, cycle, "state", "light.on", CASA, cycle)
        assert prune(writer).deleted_by_type[0] == ("light.on", count - 1)
        assert rows(writer) == ((count, "state"),)
        writer.close()
