"""Global fact-store byte pressure evicts oldest rows without losing current state."""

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
from custom_components.heima.v3.storage.global_retention_watermark import (
    EnforceGlobalWatermark,
    fact_store_bytes,
)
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
BINDINGS = (
    LossStreamBinding("event.a", "event", "pulse.a", CASA),
    LossStreamBinding("event.b", "event", "pulse.b", CASA),
    LossStreamBinding("state.a", "state", "light.on", CASA),
    LossStreamBinding("state.b", "state", "light.on", ROOM),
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


def append(writer, cycle, kind, fact_type, where):
    fact = build_house_fact(
        fact_type=fact_type,
        value="x" * 7000,
        where=where,
        when=at(cycle),
        source=FactSource("sensor", "sensor.large", correlation_id=f"cycle-{cycle}"),
        confidence=1,
    ).fact
    item = prepare_pending_fact(fact, AppendOrder(cycle, 1), kind)
    writer.run(CycleFactBatchWrite("run", CycleCommitMarker(cycle, at(cycle)), (item,)))


def rows(writer):
    return writer.run(
        lambda db: tuple(db.execute("SELECT cycle_id FROM cycle_facts_v1 ORDER BY cycle_id"))
    )


def markers(writer):
    return writer.run(ReadEarlyPruningMarkers(BINDINGS, True)).markers


def test_global_watermark_evicts_oldest_across_fact_types(tmp_path):
    writer = owner(tmp_path / "watermark.db")
    append(writer, 1, "event", "pulse.a", CASA)
    one_record_bytes = writer.run(fact_store_bytes)
    append(writer, 2, "event", "pulse.b", CASA)
    result = writer.run(EnforceGlobalWatermark(lambda _, value: value, one_record_bytes))
    assert result.before_bytes > one_record_bytes
    assert result.deleted == 1
    assert rows(writer) == ((2,),)
    assert markers(writer)[0] == ("event.a", at(1))
    assert result.after_bytes <= result.before_bytes


def test_protected_latest_states_survive_pressure(tmp_path):
    writer = owner(tmp_path / "watermark.db")
    append(writer, 1, "state", "light.on", CASA)
    append(writer, 2, "state", "light.on", ROOM)
    result = writer.run(EnforceGlobalWatermark(lambda _, value: value, 1))
    assert result.deleted == 0
    assert result.remaining_above_watermark
    assert result.protected_only
    assert rows(writer) == ((1,), (2,))
    assert all(marker is None for _, marker in markers(writer))


def test_default_watermark_does_not_prune_small_store(tmp_path):
    writer = owner(tmp_path / "watermark.db")
    append(writer, 1, "event", "pulse.a", CASA)
    result = writer.run(EnforceGlobalWatermark(lambda _, value: value))
    assert result.deleted == 0
    assert not result.remaining_above_watermark


@seed(3145)
@settings(max_examples=15)
@given(st.integers(min_value=1, max_value=4))
def test_property_tiny_watermark_exhausts_events_without_protected_pressure(count):
    with TemporaryDirectory() as directory:
        writer = owner(Path(directory) / "watermark.db")
        for day in range(1, count + 1):
            append(writer, day, "event", "pulse.a", CASA)
        result = writer.run(EnforceGlobalWatermark(lambda _, value: value, 1))
        assert result.deleted == count
        assert rows(writer) == ()
        assert not result.protected_only
        assert markers(writer)[0] == ("event.a", at(count))
        writer.close()


def test_watermark_above_specified_limit_is_rejected():
    with pytest.raises(ValueError, match="512 MiB"):
        EnforceGlobalWatermark(lambda _, value: value, 512 * 1024 * 1024 + 1)
