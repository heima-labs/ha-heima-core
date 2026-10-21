"""Count ceiling prunes oldest evictable facts and marks only affected streams."""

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
from custom_components.heima.v3.storage.count_pruning import EnforceCountCeilings
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    CycleFactBatchWrite,
    prepare_cycle_batch_schema,
)
from custom_components.heima.v3.storage.sqlite_queue_loss import (
    LossBindingWrite,
    prepare_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_retention_markers import (
    ReadEarlyPruningMarkers,
    prepare_retention_marker_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter

START = datetime(2026, 10, 1, tzinfo=UTC)
CASA = Location("casa")
ROOM = Location("room", room_id="study")
ZONE = Location("zone", zone_id="hall")
BINDINGS = (
    LossStreamBinding("house", "state", "signal", CASA),
    LossStreamBinding("room", "state", "signal", ROOM),
    LossStreamBinding("event", "event", "signal", ZONE),
)


def at(day):
    return format_instant(START + timedelta(days=day))


def owner(path):
    writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    writer.run(
        lambda db: (
            prepare_cycle_batch_schema(db),
            prepare_queue_loss_schema(db),
            prepare_retention_marker_schema(db),
        )
    )
    writer.run(LossBindingWrite(BINDINGS))
    return writer


def append(writer, cycle, kind, where):
    fact = build_house_fact(
        fact_type="signal",
        value=cycle,
        where=where,
        when=at(cycle),
        source=FactSource("sensor", "sensor.signal", correlation_id=f"cycle-{cycle}"),
        confidence=1,
    ).fact
    item = prepare_pending_fact(fact, AppendOrder(cycle, 1), kind)
    writer.run(CycleFactBatchWrite("run", CycleCommitMarker(cycle, at(cycle)), (item,)))


def prune(writer, limit):
    return writer.run(EnforceCountCeilings(("signal",), lambda _type, value: value, limit))


def rows(writer):
    return writer.run(
        lambda db: tuple(db.execute("SELECT cycle_id FROM cycle_facts_v1 ORDER BY cycle_id"))
    )


def markers(writer):
    return writer.run(ReadEarlyPruningMarkers(BINDINGS, True))


def test_count_prunes_oldest_superseded_state_only_and_marks_its_stream(tmp_path):
    writer = owner(tmp_path / "count.db")
    append(writer, 1, "state", CASA)
    append(writer, 2, "state", CASA)
    append(writer, 3, "event", ZONE)
    append(writer, 4, "state", ROOM)
    append(writer, 5, "state", CASA)
    result = prune(writer, 3)[0]
    assert result.deleted == 2
    assert not result.protected_over_ceiling
    assert rows(writer) == ((3,), (4,), (5,))
    assert markers(writer).markers == (("house", at(2)), ("room", None), ("event", None))


def test_oldest_event_is_evictable_and_other_type_is_unaffected(tmp_path):
    writer = owner(tmp_path / "count.db")
    append(writer, 1, "event", ZONE)
    append(writer, 2, "state", CASA)
    append(writer, 3, "state", ROOM)
    assert prune(writer, 2)[0].deleted == 1
    assert rows(writer) == ((2,), (3,))
    assert markers(writer).markers[2] == ("event", at(1))


def test_protected_cardinality_over_ceiling_is_reported_without_deletion(tmp_path):
    writer = owner(tmp_path / "count.db")
    append(writer, 1, "state", CASA)
    append(writer, 2, "state", ROOM)
    result = prune(writer, 1)[0]
    assert result.deleted == 0
    assert result.protected_over_ceiling
    assert rows(writer) == ((1,), (2,))


@seed(3145)
@settings(max_examples=20)
@given(st.integers(min_value=1, max_value=6))
def test_property_event_ceiling_keeps_latest_occurrences(count):
    with TemporaryDirectory() as directory:
        writer = owner(Path(directory) / "count.db")
        for day in range(1, count + 1):
            append(writer, day, "event", ZONE)
        assert prune(writer, 2)[0].deleted == max(0, count - 2)
        assert rows(writer) == tuple((day,) for day in range(max(1, count - 1), count + 1))
        writer.close()


def test_ceiling_cannot_exceed_specified_hard_limit():
    with pytest.raises(ValueError, match="50,000"):
        EnforceCountCeilings(("signal",), lambda _, value: value, 50_001)
