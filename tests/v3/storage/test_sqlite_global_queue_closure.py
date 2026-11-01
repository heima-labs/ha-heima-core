"""Proof matching and real SQLite atomic receipt/slot behavior."""

import asyncio
import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.fact_retry_queue import FactRetryQueue
from custom_components.heima.v3.runtime.intake_evidence import HAIntakeCollector
from custom_components.heima.v3.runtime.pending_facts import prepare_pending_fact
from custom_components.heima.v3.runtime.queue_loss import (
    GLOBAL_LOSS_RESERVE_BYTES,
    LossStreamBinding,
    extend_global_loss,
    open_global_loss,
)
from custom_components.heima.v3.runtime.state_acceptance import (
    AppendOrder,
    StateAcceptanceCoordinator,
)
from custom_components.heima.v3.runtime.state_producers import (
    PreparedStateProducerGeneration,
)
from custom_components.heima.v3.storage.accounting_inventory import (
    AccountedSQLResult,
    AccountingInventory,
    AccountingResolution,
)
from custom_components.heima.v3.storage.cycle_append_accounting import (
    CycleAppendAccounting,
)
from custom_components.heima.v3.storage.global_closure_sequence import GlobalClosureSequence
from custom_components.heima.v3.storage.sqlite_continuity_watermark import (
    ContinuityWatermarkWrite,
    prepare_continuity_watermark_schema,
)
from custom_components.heima.v3.storage.sqlite_global_queue_closure import (
    GlobalEpochClosureWrite,
    compose_global_epoch_closure,
    prepare_global_queue_closure_schema,
)
from custom_components.heima.v3.storage.sqlite_global_queue_loss import (
    GlobalEpochWrite,
    prepare_global_queue_loss_schema,
)
from custom_components.heima.v3.storage.sqlite_process_interruption import (
    OpenHardCrashInterruption,
    prepare_process_interruption_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import (
    SQLiteTransactionWriter,
)
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost, TransactionResult

START = datetime(2026, 10, 16, tzinfo=UTC)


def at(second):
    return format_instant(START + timedelta(seconds=second))


def loss():
    return open_global_loss(at(1), at(2), at(5), AppendOrder(5, 3))


def proof(*, when=10, with_pending=False, after_intake=False):
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None, last_cycle_id=5)
    cycle = coordinator.begin_cycle(at(when), "closure")
    inventory = AccountingInventory()
    appends = CycleAppendAccounting(inventory, cycle.cycle_id)
    if with_pending and not after_intake:
        appends.register_append(coordinator.allocate_order(cycle), "fact")
    barrier = coordinator.capture_input_barrier(cycle)
    collector = HAIntakeCollector(
        cycle_id=cycle.cycle_id,
        generation_id="generation",
        staged_binding_ids=("sensor",),
    )
    collector.record(cycle_id=cycle.cycle_id, binding_id="sensor", available=False)
    intake = collector.seal(barrier, source_health_valid=True)
    if with_pending and after_intake:
        appends.register_append(coordinator.allocate_order(cycle), "fact")
    snapshot = appends.seal(coordinator.complete_cycle(cycle))
    return intake, snapshot


def candidate(*, epoch_id="epoch", intake=None, snapshot=None, expected_loss=None, **kwargs):
    if intake is None or snapshot is None:
        intake, snapshot = proof()
    return compose_global_epoch_closure(
        epoch_id=epoch_id,
        expected_loss=loss() if expected_loss is None else expected_loss,
        intake=intake,
        snapshot=snapshot,
        accounting_run_id="run-1",
        previously_accounted_through=0,
        inventory_complete=kwargs.get("inventory_complete", True),
        producer_blocked_at=kwargs.get("producer_blocked_at"),
    )


def writer(path):
    owner = SQLiteTransactionWriter(path, busy_timeout_ms=0)

    def schema(connection):
        prepare_global_queue_loss_schema(connection)
        prepare_global_queue_closure_schema(connection)

    owner.run(schema)
    return owner


def rows(path):
    with closing(sqlite3.connect(path, autocommit=True)) as connection:
        epochs = tuple(
            connection.execute("SELECT * FROM global_queue_loss_epochs_v1 ORDER BY epoch_id")
        )
        receipts = tuple(
            connection.execute("SELECT * FROM global_queue_loss_closures_v1 ORDER BY epoch_id")
        )
    return epochs, receipts


def queue_with_open_epoch():
    where = Location("casa")
    source = FactSource("sensor", "sensor.a", None, None, None, "heima", "origin")
    queue = FactRetryQueue(
        (LossStreamBinding("state.a", "state", "signal.a", where),),
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES,
    )

    def fact(cycle_id):
        value = build_house_fact(
            fact_type="signal.a",
            value="x" * 500,
            where=where,
            when=at(cycle_id),
            source=source,
            confidence=1,
        ).fact
        return prepare_pending_fact(value, AppendOrder(cycle_id, 1), "state")

    queue.admit(fact(5))
    old = queue.global_loss
    queue.acknowledge(queue.lease_through(AppendOrder(5, 1)))
    return queue, old, fact


def test_closure_receipt_and_open_slot_commit_atomically_and_replay(tmp_path):
    path = tmp_path / "closure.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", loss()))
    operation = candidate()
    assert type(operation) is GlobalEpochClosureWrite
    assert owner.run(operation) is True
    assert owner.run(operation) is False
    owner.close()
    again = writer(path)
    assert again.run(operation) is False
    epochs, receipts = rows(path)
    assert epochs == (("epoch", at(1), at(2), at(5), 5, 3, None),)
    assert receipts == (operation.receipt,)
    later_intake, later_snapshot = proof(when=11)
    with pytest.raises(ValueError, match="different or missing"):
        again.run(candidate(intake=later_intake, snapshot=later_snapshot))
    assert rows(path) == (epochs, receipts)


@pytest.mark.parametrize("pending_after_intake", [False, True])
def test_unsettled_append_on_either_side_of_intake_prevents_closure(
    pending_after_intake,
):
    intake, snapshot = proof(with_pending=True, after_intake=pending_after_intake)
    with pytest.raises(ValueError, match="unaccounted"):
        candidate(intake=intake, snapshot=snapshot)


def test_wrong_intake_barrier_and_incomplete_inventory_prevent_closure():
    intake, snapshot = proof()
    foreign_intake, _ = proof()
    with pytest.raises(ValueError, match="original barrier"):
        candidate(intake=foreign_intake, snapshot=snapshot)
    with pytest.raises(ValueError, match="unaccounted"):
        candidate(intake=intake, snapshot=snapshot, inventory_complete=False)
    with pytest.raises(ValueError, match="unaccounted"):
        candidate(intake=intake, snapshot=snapshot, producer_blocked_at=at(10))


def test_sequence_rejects_unaccounted_snapshot_before_cutting_queue():
    queue = FactRetryQueue(
        (LossStreamBinding("state.a", "state", "signal.a", Location("casa")),),
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES,
    )
    intake, snapshot = proof(with_pending=True)
    with pytest.raises(ValueError, match="unaccounted"):
        GlobalClosureSequence(
            queue,
            epoch_id="epoch",
            expected_loss=loss(),
            intake=intake,
            snapshot=snapshot,
            accounting_run_id="run-1",
            previously_accounted_through=0,
            inventory_complete=True,
            producer_blocked_at=None,
        )
    assert queue.closing_global_loss is None


@settings(max_examples=20, deadline=None)
@given(st.booleans(), st.booleans(), st.booleans())
def test_sequence_cuts_only_a_complete_unblocked_accounted_prefix(
    inventory_complete, with_pending, producer_blocked
):
    queue, old, _ = queue_with_open_epoch()
    intake, snapshot = proof(with_pending=with_pending)
    kwargs = dict(
        epoch_id="epoch",
        expected_loss=old,
        intake=intake,
        snapshot=snapshot,
        accounting_run_id="run-1",
        previously_accounted_through=0,
        inventory_complete=inventory_complete,
        producer_blocked_at=at(10) if producer_blocked else None,
    )
    eligible = inventory_complete and not with_pending and not producer_blocked
    if eligible:
        GlobalClosureSequence(queue, **kwargs)
        assert queue.closing_global_loss is old
    else:
        with pytest.raises(ValueError, match="unaccounted"):
            GlobalClosureSequence(queue, **kwargs)
        assert queue.closing_global_loss is None


async def test_sequence_binds_accounted_cut_to_exact_close_then_open(tmp_path):
    path = tmp_path / "sequence.db"
    queue, old, fact = queue_with_open_epoch()
    intake, snapshot = proof()
    sequence = GlobalClosureSequence(
        queue,
        epoch_id="epoch",
        expected_loss=old,
        intake=intake,
        snapshot=snapshot,
        accounting_run_id="run-1",
        previously_accounted_through=0,
        inventory_complete=True,
        producer_blocked_at=None,
    )
    assert queue.closing_global_loss is old

    def setup():
        owner = writer(path)
        owner.run(GlobalEpochWrite("epoch", old))
        owner.close()

    await asyncio.to_thread(setup)
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    try:
        async with host.exclusive():
            close = sequence.dispatch_close(host)
            queue.admit(fact(11))
            assert sequence.opening_required
            with pytest.raises(RuntimeError, match="settled close"):
                sequence.dispatch_new_opening(host, "next")
            completion = await host.wait(close)
            assert completion.error is None
            sequence.settle_close(host, close, completion, retained=True)
            assert (await asyncio.to_thread(rows, path))[0] == (
                ("epoch", at(5), at(5), at(5), 5, 1, None),
            )
            with pytest.raises(RuntimeError, match="opening"):
                queue.lease_through(AppendOrder(11, 1))
            with pytest.raises(ValueError, match="distinct ID"):
                sequence.dispatch_new_opening(host, "epoch")
            opening = sequence.dispatch_new_opening(host, "next")
            with pytest.raises(ValueError, match="cannot change"):
                sequence.dispatch_new_opening(host, "different")
            opened = await host.wait(opening)
            assert opened.error is None
            sequence.settle_new_opening(host, opening, opened, retained=False)
            assert not sequence.opening_required
            assert (await asyncio.to_thread(rows, path))[0][1] == (
                "next",
                at(11),
                at(11),
                at(11),
                11,
                1,
                1,
            )
    finally:
        await host.aclose()


async def test_sequence_retries_uncertain_close_before_new_epoch(tmp_path):
    path = tmp_path / "uncertain-sequence.db"
    queue, old, fact = queue_with_open_epoch()
    intake, snapshot = proof()
    sequence = GlobalClosureSequence(
        queue,
        epoch_id="epoch",
        expected_loss=old,
        intake=intake,
        snapshot=snapshot,
        accounting_run_id="run-1",
        previously_accounted_through=0,
        inventory_complete=True,
        producer_blocked_at=None,
    )

    def setup():
        owner = writer(path)
        owner.run(GlobalEpochWrite("epoch", old))
        owner.close()

    await asyncio.to_thread(setup)
    fail_once = [True]

    class FailingCloseWriter(SQLiteTransactionWriter):
        def run(self, operation):
            if fail_once[0]:
                fail_once[0] = False

                def rolled_back(connection):
                    operation(connection)
                    raise RuntimeError("injected uncertain close")

                return super().run(rolled_back)
            return super().run(operation)

    host = SQLiteWriterHost(partial(FailingCloseWriter, path, busy_timeout_ms=0))
    try:
        async with host.exclusive():
            first = sequence.dispatch_close(host)
            queue.admit(fact(11))
            failed = await host.wait(first)
            assert isinstance(failed.error, RuntimeError)
            sequence.settle_close(host, first, failed, retained=True)
            assert queue.closing_global_loss is old
            with pytest.raises(RuntimeError, match="settled close"):
                sequence.dispatch_new_opening(host, "next")
            retry = sequence.dispatch_close(host, retry_failed=True)
            committed = await host.wait(retry)
            assert committed.error is None
            sequence.settle_close(host, retry, committed, retained=True)
            opening = sequence.dispatch_new_opening(host, "next")
            opened = await host.wait(opening)
            assert opened.error is None
            sequence.settle_new_opening(host, opening, opened, retained=False)
            assert not sequence.opening_required
    finally:
        await host.aclose()
    epochs, receipts = await asyncio.to_thread(rows, path)
    assert epochs[0][6] is None and epochs[1][6] == 1
    assert len(receipts) == 1


async def test_sequence_replays_close_after_lost_postcommit_ack(tmp_path):
    path = tmp_path / "committed-uncertain.db"
    queue, old, fact = queue_with_open_epoch()
    intake, snapshot = proof()
    sequence = GlobalClosureSequence(
        queue,
        epoch_id="epoch",
        expected_loss=old,
        intake=intake,
        snapshot=snapshot,
        accounting_run_id="run-1",
        previously_accounted_through=0,
        inventory_complete=True,
        producer_blocked_at=None,
    )

    def setup():
        owner = writer(path)
        owner.run(GlobalEpochWrite("epoch", old))
        owner.close()

    await asyncio.to_thread(setup)
    lose_ack = [True]

    class LostAckWriter(SQLiteTransactionWriter):
        def run(self, operation):
            result = super().run(operation)
            if lose_ack[0]:
                lose_ack[0] = False
                self.close()
                raise RuntimeError("postcommit acknowledgement lost")
            return result

    host = SQLiteWriterHost(partial(LostAckWriter, path, busy_timeout_ms=0))
    try:
        async with host.exclusive():
            first = sequence.dispatch_close(host)
            queue.admit(fact(11))
            uncertain = await host.wait(first)
            assert isinstance(uncertain.error, RuntimeError)
            sequence.settle_close(host, first, uncertain, retained=True)
            epochs, receipts = await asyncio.to_thread(rows, path)
            assert epochs == (("epoch", at(5), at(5), at(5), 5, 1, None),)
            assert len(receipts) == 1
            assert queue.closing_global_loss is old
            retry = sequence.dispatch_close(host, retry_failed=True)
            replayed = await host.wait(retry)
            assert replayed.error is None and replayed.value is False
            sequence.settle_close(host, retry, replayed, retained=True)
            opening = sequence.dispatch_new_opening(host, "next")
            opened = await host.wait(opening)
            sequence.settle_new_opening(host, opening, opened, retained=False)
            assert not sequence.opening_required
    finally:
        await host.aclose()


async def test_reopened_database_keeps_watermark_behind_unopened_later_loss(tmp_path):
    path = tmp_path / "restart-window.db"
    queue, old, fact = queue_with_open_epoch()
    intake, snapshot = proof()
    sequence = GlobalClosureSequence(
        queue,
        epoch_id="epoch",
        expected_loss=old,
        intake=intake,
        snapshot=snapshot,
        accounting_run_id="run-1",
        previously_accounted_through=0,
        inventory_complete=True,
        producer_blocked_at=None,
    )

    def setup():
        owner = writer(path)
        owner.run(prepare_continuity_watermark_schema)
        owner.run(ContinuityWatermarkWrite(at(4)))
        owner.run(GlobalEpochWrite("epoch", old))
        owner.close()

    await asyncio.to_thread(setup)
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    try:
        async with host.exclusive():
            close = sequence.dispatch_close(host)
            queue.admit(fact(11))
            committed = await host.wait(close)
            sequence.settle_close(host, close, committed, retained=True)
            assert sequence.opening_required
    finally:
        await host.aclose()

    def read_after_restart():
        with closing(sqlite3.connect(path, autocommit=True)) as connection:
            watermark = connection.execute(
                "SELECT observed_at FROM continuity_watermark_v1 WHERE slot = 1"
            ).fetchone()
            epochs = tuple(
                connection.execute("SELECT epoch_id, open_slot FROM global_queue_loss_epochs_v1")
            )
            receipt = connection.execute(
                "SELECT COUNT(*) FROM global_queue_loss_closures_v1"
            ).fetchone()
            return watermark, epochs, receipt

    watermark, epochs, receipt = await asyncio.to_thread(read_after_restart)
    assert watermark == (at(4),)
    assert epochs == (("epoch", None),)
    assert receipt == (1,)
    assert watermark[0] < at(11)

    def startup_opening():
        owner = SQLiteTransactionWriter(path, busy_timeout_ms=0)
        owner.run(prepare_process_interruption_schema)
        result = owner.run(OpenHardCrashInterruption())
        owner.close()
        return result

    opened = await asyncio.to_thread(startup_opening)
    assert opened.opened and opened.start_at == at(4)


async def test_sequence_reopens_same_epoch_when_loss_grows_during_opening(tmp_path):
    path = tmp_path / "growing-opening.db"
    queue, old, fact = queue_with_open_epoch()
    intake, snapshot = proof()
    sequence = GlobalClosureSequence(
        queue,
        epoch_id="epoch",
        expected_loss=old,
        intake=intake,
        snapshot=snapshot,
        accounting_run_id="run-1",
        previously_accounted_through=0,
        inventory_complete=True,
        producer_blocked_at=None,
    )

    def setup():
        owner = writer(path)
        owner.run(GlobalEpochWrite("epoch", old))
        owner.close()

    await asyncio.to_thread(setup)
    entered, release = Event(), Event()

    class HoldingOpeningWriter(SQLiteTransactionWriter):
        calls = 0

        def run(self, operation):
            self.calls += 1
            if self.calls == 2:

                def held(connection):
                    result = operation(connection)
                    entered.set()
                    assert release.wait(5)
                    return result

                return super().run(held)
            return super().run(operation)

    host = SQLiteWriterHost(partial(HoldingOpeningWriter, path, busy_timeout_ms=0))
    try:
        async with host.exclusive():
            close = sequence.dispatch_close(host)
            queue.admit(fact(11))
            committed = await host.wait(close)
            sequence.settle_close(host, close, committed, retained=True)
            first_opening = sequence.dispatch_new_opening(host, "next")
            assert await asyncio.to_thread(entered.wait, 5)
            queue.admit(fact(12))
            assert sequence.opening_required
            release.set()
            first_completion = await host.wait(first_opening)
            assert first_completion.error is None
            sequence.settle_new_opening(host, first_opening, first_completion, retained=True)
            assert sequence.opening_required
            with pytest.raises(RuntimeError, match="opening"):
                queue.lease_through(AppendOrder(12, 1))
            second_opening = sequence.dispatch_new_opening(host, "next")
            second_completion = await host.wait(second_opening)
            assert second_completion.error is None
            sequence.settle_new_opening(host, second_opening, second_completion, retained=False)
            assert not sequence.opening_required
    finally:
        release.set()
        await host.aclose()
    epochs, _ = await asyncio.to_thread(rows, path)
    assert epochs[1] == ("next", at(11), at(12), at(12), 12, 1, 1)


async def test_later_dag_append_needs_matched_receipt_before_closure(tmp_path):
    generation = object.__new__(PreparedStateProducerGeneration)
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None, last_cycle_id=5)
    cycle = coordinator.begin_cycle(at(10), "closure")
    inventory = AccountingInventory()
    appends = CycleAppendAccounting(inventory, cycle.cycle_id)
    barrier = coordinator.capture_input_barrier(cycle)
    collector = HAIntakeCollector(
        cycle_id=cycle.cycle_id, generation_id="generation", staged_binding_ids=()
    )
    intake = collector.seal(barrier, source_health_valid=True)
    item = appends.register_append(coordinator.allocate_order(cycle), "fact")
    snapshot = appends.seal(coordinator.complete_cycle(cycle))
    assert intake.barrier.max_append_ordinal == 0
    assert snapshot.completed.max_append_ordinal == 1
    with pytest.raises(ValueError, match="unaccounted"):
        candidate(intake=intake, snapshot=snapshot)

    path = tmp_path / "accounted.db"
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    resolution = (AccountingResolution(item, "written"),)

    def write(connection):
        connection.execute("CREATE TABLE durable_fact (id INTEGER PRIMARY KEY)").close()
        connection.execute("INSERT INTO durable_fact VALUES (1)").close()
        return TransactionResult(AccountedSQLResult(resolution), True)

    try:
        async with host.exclusive():
            attempt = inventory.dispatch(host, "fact", resolution, write)
            completion = await host.wait(attempt)
            inventory.settle(host, attempt, completion, retained=True)
    finally:
        await host.aclose()
    assert candidate(intake=intake, snapshot=snapshot).receipt[4] == 1


@pytest.mark.parametrize("when", [2, 5])
def test_intake_at_or_before_known_loss_or_invalidation_rejects(when):
    intake, snapshot = proof(when=when)
    with pytest.raises(ValueError, match="follow every known global loss"):
        candidate(intake=intake, snapshot=snapshot)


def test_intake_equal_to_later_loss_rejects_independently_of_invalidation():
    intake, snapshot = proof(when=8)
    later_loss = extend_global_loss(loss(), at(1), at(8))
    with pytest.raises(ValueError, match="follow every known global loss"):
        candidate(intake=intake, snapshot=snapshot, expected_loss=later_loss)


def test_intake_in_invalidation_cycle_rejects():
    intake, snapshot = proof()
    with pytest.raises(ValueError, match="follow global invalidation cycle"):
        candidate(
            intake=intake,
            snapshot=snapshot,
            expected_loss=replace(loss(), invalidation_order=AppendOrder(6, 1)),
        )


def test_persisted_loss_change_rejects_stale_closure_without_receipt(tmp_path):
    path = tmp_path / "closure.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", loss()))
    operation = candidate()
    owner.run(GlobalEpochWrite("epoch", extend_global_loss(loss(), at(1), at(7))))
    original = rows(path)
    with pytest.raises(ValueError, match="changed"):
        owner.run(operation)
    assert rows(path) == original


def test_missing_epoch_and_other_open_epoch_reject_without_receipt(tmp_path):
    path = tmp_path / "closure.db"
    owner = writer(path)
    operation = candidate()
    with pytest.raises(ValueError, match="changed or another"):
        owner.run(operation)
    assert rows(path) == ((), ())
    owner = writer(path)
    owner.run(GlobalEpochWrite("other", loss()))
    original = rows(path)
    with pytest.raises(ValueError, match="changed or another"):
        owner.run(operation)
    assert rows(path) == original


@pytest.mark.parametrize("damage", ["missing_receipt", "premature_receipt"])
def test_inconsistent_durable_slot_and_receipt_reject(tmp_path, damage):
    path = tmp_path / "closure.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", loss()))
    operation = candidate()
    if damage == "missing_receipt":
        owner.run(
            lambda connection: connection.execute(
                "UPDATE global_queue_loss_epochs_v1 SET open_slot = NULL"
            ).close()
        )
        match = "different or missing"
    else:
        owner.run(
            lambda connection: connection.execute(
                "INSERT INTO global_queue_loss_closures_v1 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                operation.receipt,
            ).close()
        )
        match = "invalid closure state"
    original = rows(path)
    with pytest.raises(ValueError, match=match):
        owner.run(operation)
    assert rows(path) == original


def test_transaction_failure_rolls_back_receipt_and_open_slot(tmp_path):
    path = tmp_path / "closure.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", loss()))
    operation = candidate()

    def failing_batch(connection):
        operation(connection)
        raise RuntimeError("next write failed")

    with pytest.raises(RuntimeError, match="next write failed"):
        owner.run(failing_batch)
    assert rows(path) == ((("epoch", at(1), at(2), at(5), 5, 3, 1),), ())


def test_second_epoch_can_open_after_close_and_old_replay_cannot_hide_it(tmp_path):
    path = tmp_path / "closure.db"
    owner = writer(path)
    owner.run(GlobalEpochWrite("epoch", loss()))
    operation = candidate()
    owner.run(operation)
    later = open_global_loss(at(12), at(12), at(12), AppendOrder(7, 1))
    owner.run(GlobalEpochWrite("next", later))
    original = rows(path)
    with pytest.raises(ValueError, match="another epoch"):
        owner.run(operation)
    assert rows(path) == original


@pytest.mark.parametrize("fail_close", [False, True])
async def test_held_close_commit_forks_later_loss_and_opens_before_fact_leases(
    tmp_path, fail_close
):
    path = tmp_path / "closure-race.db"
    where = Location("casa")
    source = FactSource("sensor", "sensor.a", None, None, None, "heima", "origin")
    queue = FactRetryQueue(
        (LossStreamBinding("state.a", "state", "signal.a", where),),
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES,
    )

    def fact(cycle_id):
        value = build_house_fact(
            fact_type="signal.a",
            value="x" * 500,
            where=where,
            when=at(cycle_id),
            source=source,
            confidence=1,
        ).fact
        return prepare_pending_fact(value, AppendOrder(cycle_id, 1), "state")

    queue.admit(fact(5))
    old = queue.global_loss

    def setup():
        owner = writer(path)
        owner.run(GlobalEpochWrite("epoch", old))
        owner.close()

    await asyncio.to_thread(setup)
    queue.acknowledge(queue.lease_through(AppendOrder(5, 1)))
    intake, snapshot = proof()
    operation = candidate(intake=intake, snapshot=snapshot, expected_loss=old)
    queue.begin_global_closure(snapshot.completed, old)

    entered, release = Event(), Event()
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))

    def held_close(connection):
        changed = operation(connection)
        entered.set()
        assert release.wait(5)
        if fail_close:
            raise RuntimeError("injected close failure")
        return TransactionResult(changed, changed)

    try:
        async with host.exclusive():
            close_attempt = host.dispatch("closure", held_close, write_pending=True)
            assert await asyncio.to_thread(entered.wait, 5)
            queue.admit(fact(11))
            assert queue.closing_global_loss is old
            assert queue.global_loss.first_lost_at == at(11)
            with pytest.raises(RuntimeError, match="Closure"):
                queue.lease_through(AppendOrder(11, 1))
            release.set()
            close_completion = await host.wait(close_attempt)
            assert (close_completion.error is not None) is fail_close
            host.settle(close_attempt, close_completion, retained=True)
            if fail_close:
                with pytest.raises(RuntimeError, match="Closure"):
                    queue.lease_through(AppendOrder(11, 1))
                retry = host.dispatch(
                    "closure",
                    lambda connection: TransactionResult(operation(connection), True),
                    write_pending=True,
                    retry_failed=True,
                )
                retry_completion = await host.wait(retry)
                assert retry_completion.error is None
                host.settle(retry, retry_completion, retained=True)
            queue.complete_global_closure()
            with pytest.raises(RuntimeError, match="opening"):
                queue.lease_through(AppendOrder(11, 1))
            opening = queue.lease_new_epoch_opening()
            next_epoch = GlobalEpochWrite("next", opening.global_loss)
            open_attempt = host.dispatch(
                "opening",
                lambda connection: TransactionResult(next_epoch(connection), True),
                write_pending=True,
            )
            open_completion = await host.wait(open_attempt)
            assert open_completion.error is None
            host.settle(open_attempt, open_completion, retained=False)
            queue.acknowledge(opening)
    finally:
        release.set()
        await host.aclose()
    epochs, receipts = rows(path)
    assert epochs[0][6] is None and epochs[1][6] == 1
    assert receipts == (operation.receipt,)


def test_closure_needs_transaction_and_factory(tmp_path):
    with pytest.raises(TypeError, match="Build a closure"):
        GlobalEpochClosureWrite()
    path = tmp_path / "closure.db"
    writer(path).close()
    with (
        closing(sqlite3.connect(path, autocommit=True)) as connection,
        pytest.raises(RuntimeError, match="explicit transaction"),
    ):
        candidate()(connection)


@settings(max_examples=20, deadline=None)
@given(st.integers(min_value=6, max_value=100))
def test_property_fresh_later_cycle_closes_once_and_replays(when):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "closure.db"
        owner = writer(path)
        owner.run(GlobalEpochWrite("epoch", loss()))
        intake, snapshot = proof(when=when)
        operation = candidate(intake=intake, snapshot=snapshot)
        assert owner.run(operation) is True
        assert owner.run(operation) is False
        assert rows(path)[1] == (operation.receipt,)
        owner.close()
