"""An early-pruning marker expires only after applied time retention subsumes it."""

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
from custom_components.heima.v3.storage.prune_retention_metadata import (
    PruneObsoleteEarlyMarkers,
)
from custom_components.heima.v3.storage.retention_steps import TimeRetentionStep
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    CycleFactBatchWrite,
    prepare_cycle_batch_schema,
)
from custom_components.heima.v3.storage.sqlite_queue_loss import (
    LossBindingWrite,
    prepare_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_retention_markers import (
    EarlyPruningMarker,
    EarlyPruningWrite,
    ReadEarlyPruningMarkers,
    prepare_retention_marker_schema,
)
from custom_components.heima.v3.storage.sqlite_retention_time_floors import (
    AdvanceTimePruningFloor,
    RetentionTypeWindow,
    prepare_retention_time_floor_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter

START = datetime(2026, 10, 17, tzinfo=UTC)
STATE = LossStreamBinding("state", "state", "signal", Location("casa"))
EVENT = LossStreamBinding("event", "event", "signal.event", Location("casa"))


def decode_value(_type, value):
    return value


def at(second):
    return format_instant(START + timedelta(seconds=second))


def writer(path):
    owner = SQLiteTransactionWriter(path, busy_timeout_ms=0)

    def stage(db):
        prepare_cycle_batch_schema(db)
        prepare_queue_loss_schema(db)
        prepare_retention_time_floor_schema(db)
        prepare_retention_marker_schema(db)
        LossBindingWrite((STATE, EVENT))(db)

    owner.run(stage)
    return owner


def record(owner, second, kind):
    fact = build_house_fact(
        fact_type="signal" if kind == "state" else "signal.event",
        value=second,
        where=Location("casa"),
        when=at(second),
        source=FactSource("sensor", "sensor.a", correlation_id=f"cycle-{second}"),
        confidence=1,
    ).fact
    owner.run(
        CycleFactBatchWrite(
            "run",
            CycleCommitMarker(second, at(second)),
            (prepare_pending_fact(fact, AppendOrder(second, 1), kind),),
        )
    )


def markers(owner):
    return owner.run(ReadEarlyPruningMarkers((STATE, EVENT), True)).markers


def test_applied_time_prune_subsumes_event_and_state_markers(tmp_path):
    owner = writer(tmp_path / "metadata.db")
    record(owner, 5, "state")
    record(owner, 6, "event")
    record(owner, 20, "state")
    owner.run(
        EarlyPruningWrite((EarlyPruningMarker("state", at(4)), EarlyPruningMarker("event", at(4))))
    )
    assert owner.run(PruneObsoleteEarlyMarkers(decode_value)) == 0
    cutoff_now = format_instant(START + timedelta(days=14, seconds=10))
    pruned = owner.run(
        TimeRetentionStep(
            cutoff_now,
            (RetentionTypeWindow("signal", ()), RetentionTypeWindow("signal.event", ())),
        )
    )
    assert pruned.deleted == 1
    assert (
        owner.run(
            TimeRetentionStep(
                cutoff_now,
                (RetentionTypeWindow("signal", ()), RetentionTypeWindow("signal.event", ())),
            )
        ).deleted
        == 1
    )
    assert owner.run(PruneObsoleteEarlyMarkers(decode_value)) == 2
    assert markers(owner) == (("state", None), ("event", None))
    assert owner.run(PruneObsoleteEarlyMarkers(decode_value)) == 0


def test_equal_cutoff_and_protected_old_state_keep_marker(tmp_path):
    owner = writer(tmp_path / "metadata.db")
    record(owner, 5, "state")
    owner.run(
        EarlyPruningWrite((EarlyPruningMarker("state", at(6)), EarlyPruningMarker("event", at(10))))
    )
    owner.run(AdvanceTimePruningFloor("signal", at(10)))
    owner.run(AdvanceTimePruningFloor("signal.event", at(10)))
    assert owner.run(PruneObsoleteEarlyMarkers(decode_value)) == 0
    assert markers(owner) == (("state", at(6)), ("event", at(10)))


@seed(3145)
@settings(max_examples=15)
@given(st.integers(min_value=1, max_value=9))
def test_property_event_marker_before_applied_cutoff_expires(second):
    with TemporaryDirectory() as directory:
        owner = writer(Path(directory) / "metadata.db")
        owner.run(EarlyPruningWrite((EarlyPruningMarker("event", at(second)),)))
        owner.run(AdvanceTimePruningFloor("signal.event", at(10)))
        assert owner.run(PruneObsoleteEarlyMarkers(decode_value)) == 1
        assert markers(owner)[1] == ("event", None)


def test_pruning_requires_transaction(tmp_path):
    owner = writer(tmp_path / "metadata.db")
    with pytest.raises(RuntimeError, match="explicit transaction"):
        PruneObsoleteEarlyMarkers(decode_value)(owner._connection)
