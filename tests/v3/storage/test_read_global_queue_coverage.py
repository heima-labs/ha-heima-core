"""Global overflow read uses durable epoch and exact historical seed proof."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_commit import CycleCommitMarker
from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.history_intervals import HistoryInterval
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.queue_loss import (
    LossStreamBinding,
    open_global_loss,
)
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder
from custom_components.heima.v3.storage.metadata_retention import (
    ProcessMetadataStep,
    StreamMetadataStep,
)
from custom_components.heima.v3.storage.read_global_queue_coverage import (
    ReadGlobalQueueCoverage,
)
from custom_components.heima.v3.storage.retention_steps import (
    CountRetentionStep,
    TimeRetentionStep,
)
from custom_components.heima.v3.storage.sqlite_baseline_validity import (
    BaselineSeedWrite,
    prepare_baseline_validity_schema,
)
from custom_components.heima.v3.storage.sqlite_clock_gaps import prepare_clock_gap_schema
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    CycleFactBatchWrite,
    prepare_cycle_batch_schema,
)
from custom_components.heima.v3.storage.sqlite_global_queue_closure import (
    prepare_global_queue_closure_schema,
)
from custom_components.heima.v3.storage.sqlite_global_queue_loss import (
    GlobalEpochWrite,
    prepare_global_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_process_interruption import (
    prepare_process_interruption_schema,
)
from custom_components.heima.v3.storage.sqlite_queue_loss import (
    LossBindingWrite,
    prepare_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_retention_markers import (
    prepare_retention_marker_schema,
)
from custom_components.heima.v3.storage.sqlite_retention_time_floors import (
    RetentionTypeWindow,
    prepare_retention_time_floor_schema,
)
from custom_components.heima.v3.storage.sqlite_source_age_gaps import (
    prepare_source_age_gap_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import (
    SQLiteTransactionWriter,
)

START = datetime(2026, 10, 17, tzinfo=UTC)
STATE = LossStreamBinding("state.a", "state", "signal", Location("casa"))
EVENT = LossStreamBinding("event.a", "event", "signal.event", Location("casa"))


def at(second: int):
    return format_instant(START + timedelta(seconds=second))


def writer(path):
    owner = SQLiteTransactionWriter(path, busy_timeout_ms=0)

    def schema(connection):
        prepare_cycle_batch_schema(connection)
        prepare_global_queue_loss_schema(connection)
        prepare_global_queue_closure_schema(connection)
        prepare_baseline_validity_schema(connection)
        prepare_queue_loss_schema(connection)
        prepare_retention_time_floor_schema(connection)
        prepare_retention_marker_schema(connection)
        prepare_source_age_gap_schema(connection)
        prepare_clock_gap_schema(connection)
        prepare_process_interruption_schema(connection)
        LossBindingWrite((STATE, EVENT))(connection)

    owner.run(schema)
    return owner


def epoch(first=1, invalidated=5, cycle=5):
    return open_global_loss(at(first), at(first + 1), at(invalidated), AppendOrder(cycle, 3))


def seed_fact(*, when=12, cycle=12, fact_type="signal"):
    fact = build_house_fact(
        fact_type=fact_type,
        value="on",
        where=Location("casa"),
        when=at(when),
        source=FactSource("sensor", "sensor.a", None, None, None, "heima", "origin"),
        confidence=1,
    ).fact
    return prepare_pending_fact(fact, AppendOrder(cycle, 1), "state")


def add_seed(owner, marker, item, epoch_id="epoch", *, completed_when=None):
    batch = CycleFactBatchWrite(
        "run",
        CycleCommitMarker(
            item.candidate.order.cycle_id,
            item.fact.when if completed_when is None else at(completed_when),
        ),
        (item,),
    )

    def transaction(connection):
        batch(connection)
        BaselineSeedWrite(epoch_id, marker, "run", item)(connection)

    owner.run(transaction)


def test_seed_fact_before_completion_marker_recovers_at_fact_instant(tmp_path):
    owner = writer(tmp_path / "seed-multi-instant.db")
    marker = epoch()
    owner.run(GlobalEpochWrite("epoch", marker))
    close(owner)
    add_seed(owner, marker, seed_fact(), completed_when=13)
    assert read(owner, 12, 20).status == "complete"


def close(owner, epoch_id="epoch", *, when=10, cycle=10):
    def transaction(connection):
        connection.execute(
            """INSERT INTO global_queue_loss_closures_v1 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (epoch_id, cycle, at(when), 0, 0, "generation", 1, "fingerprint", "run", 0),
        )
        connection.execute(
            "UPDATE global_queue_loss_epochs_v1 SET open_slot = NULL WHERE epoch_id = ?",
            (epoch_id,),
        )

    owner.run(transaction)


def read(owner, start, end, bindings=(STATE,), *, acknowledged=True, include_end=True):
    request = HistoryInterval(at(start), at(end), True, include_end)
    return owner.run(ReadGlobalQueueCoverage(request, bindings, acknowledged))


def test_open_epoch_affects_every_required_stream(tmp_path):
    owner = writer(tmp_path / "global.db")
    owner.run(GlobalEpochWrite("epoch", epoch()))
    assert read(owner, 0, 20, (EVENT,)).reasons == ("queue_overflow",)
    assert read(owner, 1, 20).first_incomplete_at == at(1)
    assert read(owner, 20, 30).first_incomplete_at == at(20)
    assert read(owner, 0, 20, (EVENT,), acknowledged=False).reasons == (
        "continuity_metadata_unknown",
        "queue_overflow",
    )


def test_closed_epoch_event_recovers_at_closure_but_unseeded_state_does_not(tmp_path):
    owner = writer(tmp_path / "global.db")
    owner.run(GlobalEpochWrite("epoch", epoch()))
    close(owner)
    assert read(owner, 10, 20, (EVENT,)).status == "complete"
    assert read(owner, 9, 10, (EVENT,), include_end=False).reasons == ("queue_overflow",)
    assert read(owner, 10, 20).first_incomplete_at == at(10)
    assert read(owner, 0, 1, (EVENT,), include_end=False).status == "complete"


def test_seed_recovers_only_its_state_key_at_its_instant(tmp_path):
    owner = writer(tmp_path / "global.db")
    marker = epoch()
    owner.run(GlobalEpochWrite("epoch", marker))
    close(owner)
    add_seed(owner, marker, seed_fact())
    assert read(owner, 11, 12, include_end=False).reasons == ("queue_overflow",)
    assert read(owner, 11, 11).reasons == ("queue_overflow",)
    assert read(owner, 12, 20).status == "complete"
    other = LossStreamBinding("state.b", "state", "other", Location("casa"))
    assert read(owner, 12, 20, (other,)).reasons == ("queue_overflow",)
    assert read(owner, 12, 20, (EVENT,)).status == "complete"


def test_missing_or_wrong_seed_fact_never_certifies_completeness(tmp_path):
    owner = writer(tmp_path / "global.db")
    marker = epoch()
    owner.run(GlobalEpochWrite("epoch", marker))
    close(owner)
    add_seed(owner, marker, seed_fact())

    def corrupt(connection):
        connection.execute("UPDATE cycle_facts_v1 SET kind = 'event' WHERE cycle_id = 12")

    owner.run(corrupt)
    result = read(owner, 15, 20)
    assert result.reasons == ("continuity_metadata_unknown", "queue_overflow")
    assert result.first_incomplete_at == at(15)


def test_seed_from_wrong_invalidation_generation_is_unknown(tmp_path):
    owner = writer(tmp_path / "global.db")
    marker = epoch()
    owner.run(GlobalEpochWrite("epoch", marker))
    close(owner)
    add_seed(owner, marker, seed_fact())
    owner.run(
        lambda connection: connection.execute(
            "UPDATE state_baseline_seed_history_v1 SET invalidation_ordinal = 2"
        )
    )
    assert read(owner, 15, 20).reasons == (
        "continuity_metadata_unknown",
        "queue_overflow",
    )


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM cycle_facts_v1",
        "DELETE FROM cycle_commit_markers_v1",
        "UPDATE cycle_commit_markers_v1 SET completed_at = '2026-10-17T00:00:11.000000+00:00'",
        "UPDATE cycle_facts_v1 SET fact_bytes = X'00'",
        "UPDATE cycle_facts_v1 SET kind = 'event'",
    ],
)
def test_broken_historical_fact_proof_is_unknown(tmp_path, sql):
    owner = writer(tmp_path / "global.db")
    marker = epoch()
    owner.run(GlobalEpochWrite("epoch", marker))
    close(owner)
    add_seed(owner, marker, seed_fact())
    owner.run(lambda connection: connection.execute(sql))
    assert read(owner, 15, 20).reasons == (
        "continuity_metadata_unknown",
        "queue_overflow",
    )


def test_time_pruned_seed_ledger_remains_valid_for_later_supported_window(tmp_path):
    owner = writer(tmp_path / "global.db")
    marker = epoch()
    owner.run(GlobalEpochWrite("epoch", marker))
    close(owner)
    add_seed(owner, marker, seed_fact())
    later = seed_fact(when=20, cycle=20)
    owner.run(CycleFactBatchWrite("run", CycleCommitMarker(20, at(20)), (later,)))
    cutoff_now = format_instant(START + timedelta(days=14, seconds=15))
    owner.run(TimeRetentionStep(cutoff_now, (RetentionTypeWindow("signal", ()),)))
    assert owner.run(
        lambda db: db.execute("SELECT count(*) FROM cycle_facts_v1 WHERE cycle_id = 12").fetchone()
    ) == (0,)
    assert read(owner, 20, 30).status == "complete"


def test_count_pruned_seed_ledger_remains_valid_for_later_window(tmp_path):
    owner = writer(tmp_path / "global.db")
    marker = epoch()
    owner.run(GlobalEpochWrite("epoch", marker))
    close(owner)
    add_seed(owner, marker, seed_fact())
    later = seed_fact(when=20, cycle=20)
    owner.run(CycleFactBatchWrite("run", CycleCommitMarker(20, at(20)), (later,)))
    owner.run(CountRetentionStep(1))
    assert read(owner, 20, 30).status == "complete"


def test_later_epoch_preserves_earlier_seed_but_invalidates_later_window(tmp_path):
    owner = writer(tmp_path / "global.db")
    first = epoch()
    owner.run(GlobalEpochWrite("epoch", first))
    close(owner)
    add_seed(owner, first, seed_fact())
    assert read(owner, 12, 19).status == "complete"
    second = epoch(first=20, invalidated=24, cycle=24)
    owner.run(GlobalEpochWrite("later", second))
    close(owner, "later", when=30, cycle=30)
    assert read(owner, 12, 19).status == "complete"
    assert read(owner, 30, 35).reasons == ("queue_overflow",)
    assert read(owner, 30, 35, (EVENT,)).status == "complete"
    add_seed(owner, second, seed_fact(when=33, cycle=33), "later")
    assert read(owner, 30, 33, include_end=False).reasons == ("queue_overflow",)
    assert read(owner, 33, 35).status == "complete"


def test_later_seed_ends_earlier_unseeded_epoch_after_new_invalidation(tmp_path):
    owner = writer(tmp_path / "global.db")
    first = epoch()
    owner.run(GlobalEpochWrite("epoch", first))
    close(owner)
    second = epoch(first=20, invalidated=24, cycle=24)
    owner.run(GlobalEpochWrite("later", second))
    close(owner, "later", when=30, cycle=30)
    add_seed(owner, second, seed_fact(when=33, cycle=33), "later")
    assert read(owner, 30, 33, include_end=False).reasons == ("queue_overflow",)
    assert read(owner, 33, 35).status == "complete"


@seed(3145)
@settings(max_examples=12, deadline=None)
@given(st.integers(min_value=31, max_value=40))
def test_property_later_seed_ends_every_prior_unseeded_epoch(seed_second):
    with TemporaryDirectory() as directory:
        owner = writer(Path(directory) / "global.db")
        first = epoch()
        owner.run(GlobalEpochWrite("epoch", first))
        close(owner)
        second = epoch(first=20, invalidated=24, cycle=24)
        owner.run(GlobalEpochWrite("later", second))
        close(owner, "later", when=30, cycle=30)
        add_seed(owner, second, seed_fact(when=seed_second, cycle=seed_second), "later")
        assert read(owner, 30, seed_second, include_end=False).reasons == ("queue_overflow",)
        assert read(owner, seed_second, 45).status == "complete"


def test_old_seed_reference_pruned_only_after_next_seed_exits_supported_window(
    tmp_path,
):
    owner = writer(tmp_path / "global.db")
    first = epoch()
    owner.run(GlobalEpochWrite("epoch", first))
    close(owner)
    add_seed(owner, first, seed_fact())
    second = epoch(first=20, invalidated=24, cycle=24)
    owner.run(GlobalEpochWrite("later", second))
    close(owner, "later", when=30, cycle=30)
    add_seed(owner, second, seed_fact(when=33, cycle=33), "later")

    def prune_at(second):
        now = format_instant(START + timedelta(days=14, seconds=second))
        return owner.run(StreamMetadataStep(now, (RetentionTypeWindow("signal", ()),))).deleted

    assert prune_at(32) == 0
    assert read(owner, 12, 19).status == "complete"
    retained_read = read(owner, 34, 45)
    assert prune_at(34) == 1
    assert prune_at(40) == 0
    assert owner.run(
        lambda db: db.execute("SELECT epoch_id FROM state_baseline_seed_history_v1").fetchall()
    ) == [("later",)]
    assert read(owner, 33, 45).status == "complete"
    assert read(owner, 34, 45) == retained_read
    assert read(owner, 12, 19).reasons == ("queue_overflow",)


@pytest.mark.spec("CA4-235/S5")
def test_epoch_discard_keeps_coverage_inside_retention(tmp_path):
    owner = writer(tmp_path / "global.db")
    first = epoch()
    owner.run(GlobalEpochWrite("epoch", first))
    close(owner)
    add_seed(owner, first, seed_fact(), completed_when=20)
    request = HistoryInterval(
        format_instant(START + timedelta(seconds=13)),
        format_instant(START + timedelta(seconds=20)),
        True,
        True,
    )
    reader = ReadGlobalQueueCoverage(request, (STATE,), True)
    before = owner.run(reader)
    now = format_instant(START + timedelta(days=14, seconds=13))
    key = state_identity_key("signal", Location("casa"))
    assert (
        owner.run(
            ProcessMetadataStep(now, (RetentionTypeWindow("signal", ()),), (key,), None)
        ).deleted
        == 1
    )
    assert owner.run(reader) == before


@seed(3145)
@settings(max_examples=12, deadline=None)
@given(st.integers(min_value=25, max_value=40))
def test_property_seed_reference_pruning_follows_next_seed_floor(floor_second):
    with TemporaryDirectory() as directory:
        owner = writer(Path(directory) / "global.db")
        first = epoch()
        owner.run(GlobalEpochWrite("epoch", first))
        close(owner)
        add_seed(owner, first, seed_fact())
        second = epoch(first=20, invalidated=24, cycle=24)
        owner.run(GlobalEpochWrite("later", second))
        close(owner, "later", when=30, cycle=30)
        add_seed(owner, second, seed_fact(when=33, cycle=33), "later")
        now = format_instant(START + timedelta(days=14, seconds=floor_second))
        deleted = owner.run(StreamMetadataStep(now, (RetentionTypeWindow("signal", ()),))).deleted
        assert deleted == int(floor_second > 33)
        assert read(owner, 33, 45).status == "complete"


def test_missing_closure_receipt_and_invalid_epoch_fail_closed(tmp_path):
    owner = writer(tmp_path / "global.db")
    owner.run(GlobalEpochWrite("epoch", epoch()))
    owner.run(
        lambda connection: connection.execute(
            "UPDATE global_queue_loss_epochs_v1 SET open_slot = NULL"
        )
    )
    assert read(owner, 15, 20, (EVENT,)).reasons == ("continuity_metadata_unknown",)
    owner.run(
        lambda connection: connection.execute(
            "UPDATE global_queue_loss_epochs_v1 SET first_lost_at = 'bad'"
        )
    )
    assert read(owner, 0, 20).reasons == ("continuity_metadata_unknown",)


@seed(3145)
@settings(max_examples=30, deadline=None)
@given(st.integers(min_value=11, max_value=30), st.integers(min_value=1, max_value=9))
def test_seed_boundary_property(seed_second, query_start):
    with TemporaryDirectory() as directory:
        owner = writer(Path(directory) / "global.db")
        marker = epoch()
        owner.run(GlobalEpochWrite("epoch", marker))
        close(owner)
        add_seed(owner, marker, seed_fact(when=seed_second, cycle=seed_second))
        assert read(owner, query_start, seed_second, include_end=False).reasons == (
            "queue_overflow",
        )
        assert read(owner, seed_second, 31).status == "complete"
        owner.close()


def test_requires_explicit_transaction(tmp_path):
    import sqlite3

    with sqlite3.connect(tmp_path / "global.db", autocommit=True) as connection:
        with pytest.raises(RuntimeError, match="explicit transaction"):
            ReadGlobalQueueCoverage(HistoryInterval(at(0), at(1), True, True), (), True)(connection)
