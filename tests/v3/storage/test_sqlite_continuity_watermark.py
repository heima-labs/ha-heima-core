"""L0 §4.4: complete accounting before durable monotonic watermark publication."""

from contextlib import closing
from dataclasses import FrozenInstanceError
from pathlib import Path
from sqlite3 import IntegrityError, OperationalError, connect
from tempfile import TemporaryDirectory

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.history_intervals import HistoryInterval
from custom_components.heima.v3.contracts.observation_gaps import (
    ObservationGap,
    assess_observation_coverage,
)
from custom_components.heima.v3.storage.continuity_accounting import (
    ContinuityAccountingBarrier,
    DurabilityRange,
)
from custom_components.heima.v3.storage.sqlite_continuity_watermark import (
    ContinuityWatermarkResult,
    ContinuityWatermarkWrite,
    compose_accounted_watermark,
    prepare_continuity_watermark_schema,
)
from custom_components.heima.v3.storage.sqlite_cycle_batch import prepare_cycle_batch_schema
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from tests.v3.storage.test_continuity_accounting import instant
from tests.v3.storage.test_sqlite_cycle_batch import batch
from tests.v3.storage.test_sqlite_cycle_batch import read as read_cycle
from tests.v3.storage.test_sqlite_transactions import faulty_connection


def writer(path):
    db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    db.run(prepare_continuity_watermark_schema)
    return db


def read(path):
    with closing(connect(path, autocommit=True)) as c:
        return tuple(c.execute("SELECT slot, observed_at FROM continuity_watermark_v1"))


def compose(ranges=(), through=0, *, previous=0, complete=True, blocked=None, when=10):
    return compose_accounted_watermark(
        ContinuityAccountingBarrier(through, instant(when)),
        ranges,
        previously_accounted_through=previous,
        inventory_complete=complete,
        producer_blocked_at=blocked,
    )


@pytest.mark.parametrize("outcome", ["pending", "written", "loss_pending", "loss_declared"])
@pytest.mark.parametrize("complete", [False, True])
def test_accounting_resolution_inventory_decision_table(outcome, complete):
    op = compose((DurabilityRange(1, 3, outcome),), 3, complete=complete)
    if complete and outcome in ("written", "loss_declared"):
        assert op == ContinuityWatermarkWrite(instant(10))
    else:
        assert op is None


def test_independent_audit_hole_is_not_covered_by_later_fact_receipts():
    ranges = (DurabilityRange(1, 1, "written"), DurabilityRange(3, 3, "written"))
    assert compose(ranges, 3) is None
    assert compose((ranges[0], DurabilityRange(2, 2, "loss_pending"), ranges[1]), 3) is None
    op = compose((ranges[0], DurabilityRange(2, 2, "loss_declared"), ranges[1]), 3)
    assert op == ContinuityWatermarkWrite(instant(10))


@pytest.mark.parametrize("blocked,allowed", [(None, True), (9, False), (10, False), (11, True)])
def test_producer_failure_boundary_minus_at_plus_one(blocked, allowed):
    assert (compose(blocked=None if blocked is None else instant(blocked)) is not None) is allowed


def test_empty_observation_period_advances_without_creating_a_fact(tmp_path):
    path = tmp_path / "watermark.db"
    db = writer(path)
    try:
        op = compose(through=4, previous=4)
        assert op is not None
        result = db.run(op)
        assert result == ContinuityWatermarkResult(instant(10), True)
        assert read(path) == ((1, instant(10)),)
        assert db.run(op).advanced is False  # Not a mutating-write health recovery.
    finally:
        db.close()


@pytest.mark.parametrize(
    "delta,advanced,error", [(-1, None, ValueError), (0, False, None), (1, True, None)]
)
def test_durable_watermark_never_regresses_and_exact_retry_is_noop(
    tmp_path, delta, advanced, error
):
    path = tmp_path / "watermark.db"
    db = writer(path)
    db.run(ContinuityWatermarkWrite(instant(10)))
    try:
        operation = ContinuityWatermarkWrite(instant(10 + delta))
        if error is not None:
            with pytest.raises(error):
                db.run(operation)
            assert read(path) == ((1, instant(10)),)
        else:
            result = db.run(operation)
            assert result.advanced is advanced
            assert read(path) == ((1, instant(10 + delta)),)
    finally:
        db.close()


def test_reopen_keeps_watermark_and_reconciles_exact_uncertain_commit(tmp_path, monkeypatch):
    path = tmp_path / "watermark.db"
    db = writer(path)
    db.close()
    faults = {"commit_after"}
    faulty_connection(monkeypatch, faults)
    db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    operation = ContinuityWatermarkWrite(instant(10))
    with pytest.raises(OperationalError):
        db.run(operation)
    assert read(path) == ((1, instant(10)),)  # Commit happened; no success was published.
    faults.clear()
    reopened = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        assert reopened.run(operation).advanced is False
        assert read(path) == ((1, instant(10)),)
    finally:
        reopened.close()


@pytest.mark.parametrize("failure_point", ["watermark", "after_both"])
def test_cycle_and_watermark_composition_rolls_back_together(tmp_path, failure_point):
    path = tmp_path / "watermark.db"
    db = writer(path)
    db.run(prepare_cycle_batch_schema)
    db.run(ContinuityWatermarkWrite(instant(1)))
    if failure_point == "watermark":

        def install(c):
            c.execute(
                "CREATE TRIGGER fail_watermark BEFORE INSERT ON continuity_watermark_v1 BEGIN SELECT RAISE(ABORT, 'watermark fault'); END"
            ).close()

        db.run(install)

    def composed(c):
        facts = batch()(c)
        result = ContinuityWatermarkWrite(instant(10))(c)
        assert facts.inserted and result.advanced
        if failure_point == "after_both":
            raise OperationalError("fault after both operations")
        return result

    with pytest.raises((IntegrityError, OperationalError)):
        db.run(composed)
    assert read(path) == ((1, instant(1)),)
    assert read_cycle(path) == ((), ())


def test_successful_composition_visible_only_after_transaction_commit(tmp_path):
    path = tmp_path / "watermark.db"
    db = writer(path)
    db.run(prepare_cycle_batch_schema)
    op = compose((DurabilityRange(1, 3, "written"),), 3)
    assert op is not None
    try:

        def composed(c):
            cycle = batch()(c)
            candidate = op(c)
            assert candidate.advanced and cycle.inserted
            assert read(path) == () and read_cycle(path) == ((), ())
            return candidate

        result = db.run(composed)
        assert result.observed_at == instant(10)
        assert read(path) == ((1, instant(10)),)
        assert len(read_cycle(path)[0]) == len(read_cycle(path)[1]) == 1
    finally:
        db.close()


@pytest.mark.parametrize(
    "bad", ["not-a-date", "2026-01-01T00:00:00Z", "2026-01-01T00:00:00.000000+01:00"]
)
def test_invalid_stored_metadata_is_not_normalized_or_overwritten(tmp_path, bad):
    path = tmp_path / "watermark.db"
    db = writer(path)
    db.run(lambda c: c.execute("INSERT INTO continuity_watermark_v1 VALUES (1, ?)", (bad,)).close())
    with pytest.raises((ValueError, TypeError)):
        db.run(ContinuityWatermarkWrite(instant(10)))
    assert read(path) == ((1, bad),)


def test_watermark_does_not_heal_a_durably_declared_queue_loss(tmp_path):
    path = tmp_path / "watermark.db"
    db = writer(path)
    try:
        op = compose((DurabilityRange(1, 3, "loss_declared"),), 3)
        assert op is not None
        db.run(op)
        gap = ObservationGap(HistoryInterval(instant(2), instant(5), True, True), "queue_overflow")
        coverage = assess_observation_coverage(
            HistoryInterval(instant(0), instant(10), True, True), (gap,), metadata_trustworthy=True
        )
        assert coverage.status == "incomplete" and coverage.reasons == ("queue_overflow",)
    finally:
        db.close()


def test_schema_and_operation_require_explicit_transaction(tmp_path):
    with closing(connect(tmp_path / "direct.db", autocommit=True)) as c:
        for operation in (
            prepare_continuity_watermark_schema,
            ContinuityWatermarkWrite(instant(10)),
        ):
            with pytest.raises(RuntimeError):
                operation(c)


@pytest.mark.parametrize("bad,error", [(None, TypeError), (True, TypeError), ("bad", ValueError)])
def test_operation_and_result_reject_invalid_instants(bad, error):
    for factory in (ContinuityWatermarkWrite, lambda t: ContinuityWatermarkResult(t, True)):
        with pytest.raises(error):
            factory(bad)


@pytest.mark.parametrize("bad", [None, 0, 1, "yes"])
def test_result_requires_primitive_boolean(bad):
    with pytest.raises(TypeError):
        ContinuityWatermarkResult(instant(10), bad)


def test_operation_and_result_are_frozen_slotted_and_malformed_proof_rejects():
    for value, attribute in (
        (ContinuityWatermarkWrite(instant(10)), "observed_at"),
        (ContinuityWatermarkResult(instant(10), True), "advanced"),
    ):
        assert not hasattr(value, "__dict__")
        with pytest.raises(FrozenInstanceError):
            setattr(value, attribute, None)
    with pytest.raises(ValueError):
        compose((DurabilityRange(1, 2, "written"), DurabilityRange(2, 3, "written")), 3)


@given(st.lists(st.integers(0, 1000), min_size=1, max_size=12))
@settings(max_examples=30, deadline=None)
def test_generated_observations_persist_only_monotonic_maximum_and_one_bounded_row(values):
    with TemporaryDirectory(prefix="heima-watermark-property-") as directory:
        path = Path(directory) / "watermark.db"
        db = writer(path)
        latest = None
        try:
            for value in values:
                op = compose(when=value)
                assert op is not None
                if latest is not None and value < latest:
                    with pytest.raises(ValueError):
                        db.run(op)
                    db = SQLiteTransactionWriter(path, busy_timeout_ms=0)
                else:
                    result = db.run(op)
                    assert result.advanced is (latest is None or value > latest)
                    latest = value
                assert read(path) == ((1, instant(latest)),)
        finally:
            db.close()


def test_composition_uses_same_owned_barrier_for_check_and_operation():
    times = iter((instant(0), instant(20)))

    class ChangingBarrier(ContinuityAccountingBarrier):
        @property
        def through_sequence(self):
            return 0

        @property
        def observed_at(self):
            return next(times)

    barrier = object.__new__(ChangingBarrier)
    operation = compose_accounted_watermark(
        barrier,
        (),
        previously_accounted_through=0,
        inventory_complete=True,
        producer_blocked_at=instant(10),
    )
    # The accepted accounting interface supports subclasses by copying their
    # fields. The proposed write must use that same chosen observation, never a
    # second reading that can cross a known producer blocker.
    assert operation == ContinuityWatermarkWrite(instant(0))


@pytest.mark.parametrize("bad", [None, (), object()])
def test_composition_requires_an_accounting_barrier(bad):
    with pytest.raises(TypeError):
        compose_accounted_watermark(
            bad,
            (),
            previously_accounted_through=0,
            inventory_complete=True,
            producer_blocked_at=None,
        )


@pytest.mark.parametrize("slot,when", [(0, instant(10)), (2, instant(10)), (1, None)])
def test_schema_enforces_single_watermark_slot_and_non_null_instant(tmp_path, slot, when):
    path = tmp_path / "watermark.db"
    db = writer(path)
    db.close()
    with closing(connect(path, autocommit=True)) as c:
        with pytest.raises(IntegrityError):
            c.execute("INSERT INTO continuity_watermark_v1 VALUES (?, ?)", (slot, when))
    assert read(path) == ()
