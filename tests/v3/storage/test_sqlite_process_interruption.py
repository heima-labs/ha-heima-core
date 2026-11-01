"""Hard-crash startup interruption from the last durable continuity watermark."""

import asyncio
from contextlib import closing
from functools import partial
from pathlib import Path
from sqlite3 import IntegrityError, connect
from threading import Event

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.cycle_barrier import CycleInputBarrier
from custom_components.heima.v3.contracts.history_intervals import HistoryInterval
from custom_components.heima.v3.contracts.observation import ObservationCoverage
from custom_components.heima.v3.runtime.intake_evidence import HAIntakeCollector
from custom_components.heima.v3.storage.accounting_inventory import AccountingInventory
from custom_components.heima.v3.storage.process_interruption_history import (
    ReadProcessInterruptionCoverage,
)
from custom_components.heima.v3.storage.sqlite_continuity_watermark import (
    ContinuityWatermarkWrite,
    prepare_continuity_watermark_schema,
)
from custom_components.heima.v3.storage.sqlite_process_interruption import (
    CloseProcessInterruption,
    OpenHardCrashInterruption,
    OrderlyObservationStopResult,
    ProcessInterruptionClosure,
    compose_orderly_observation_stop,
    prepare_process_interruption_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import (
    SQLiteTransactionWriter,
)
from custom_components.heima.v3.storage.startup_interruption_gate import (
    StartupInterruptionGate,
)
from custom_components.heima.v3.storage.writer_host import (
    SQLiteWriterHost,
    TransactionResult,
)
from tests.v3.support.continuity_accounting import instant


def writer(path: Path) -> SQLiteTransactionWriter:
    owner = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    owner.run(prepare_continuity_watermark_schema)
    owner.run(prepare_process_interruption_schema)
    return owner


def rows(path: Path):
    with closing(connect(path, autocommit=True)) as connection:
        return tuple(
            connection.execute(
                "SELECT interruption_id, start_at, open_slot FROM process_interruptions_v1"
            )
        )


def intake(cycle_id: int, second: int, generation: str = "generation"):
    collector = HAIntakeCollector(
        cycle_id=cycle_id, generation_id=generation, staged_binding_ids=("sensor",)
    )
    collector.record(cycle_id=cycle_id, binding_id="sensor", available=False)
    return collector.seal(CycleInputBarrier(cycle_id, instant(second), 0), source_health_valid=True)


def drained_stop(second: int):
    inventory = AccountingInventory()
    inventory.freeze_orderly_drain(instant(second))
    proof = inventory.require_written_drain(inventory_complete=True, producer_blocked_at=None)
    return compose_orderly_observation_stop("run-one", proof)


def test_orderly_stop_is_consumed_atomically_by_startup_opening(tmp_path):
    path = tmp_path / "orderly-stop.db"
    owner = writer(path)
    owner.run(ContinuityWatermarkWrite(instant(4)))
    stop = drained_stop(7)
    assert owner.run(stop).recorded
    assert not owner.run(stop).recorded
    owner.close()
    reopened = writer(path)
    first = reopened.run(OpenHardCrashInterruption())
    assert first.start_at == instant(7)
    assert not reopened.run(OpenHardCrashInterruption()).opened
    reopened.close()
    with closing(connect(path, autocommit=True)) as connection:
        assert tuple(connection.execute("SELECT * FROM orderly_observation_stops_v1")) == ()


def test_failed_stop_write_falls_back_to_hard_crash_watermark(tmp_path):
    path = tmp_path / "failed-stop.db"
    owner = writer(path)
    owner.run(ContinuityWatermarkWrite(instant(4)))
    stop = drained_stop(7)

    def fail(connection):
        stop(connection)
        raise RuntimeError("rollback stop")

    with pytest.raises(RuntimeError, match="rollback stop"):
        owner.run(fail)
    reopened = writer(path)
    assert reopened.run(OpenHardCrashInterruption()).start_at == instant(4)
    reopened.close()


def test_stale_stop_cannot_override_a_later_durable_watermark(tmp_path):
    path = tmp_path / "stale-stop.db"
    owner = writer(path)
    owner.run(ContinuityWatermarkWrite(instant(4)))
    owner.run(drained_stop(7))
    owner.run(ContinuityWatermarkWrite(instant(8)))
    owner.close()
    reopened = writer(path)
    assert reopened.run(OpenHardCrashInterruption()).start_at == instant(8)
    reopened.close()


def test_opening_rollback_keeps_orderly_stop_for_next_startup(tmp_path):
    path = tmp_path / "stop-consumption-rollback.db"
    owner = writer(path)
    owner.run(ContinuityWatermarkWrite(instant(4)))
    owner.run(drained_stop(7))

    def fail_after_open(connection):
        OpenHardCrashInterruption()(connection)
        raise RuntimeError("opening rollback")

    with pytest.raises(RuntimeError, match="opening rollback"):
        owner.run(fail_after_open)
    assert rows(path) == ()
    reopened = writer(path)
    assert reopened.run(OpenHardCrashInterruption()).start_at == instant(7)
    reopened.close()


def test_orderly_stop_rejects_open_gap_and_different_replay(tmp_path):
    path = tmp_path / "stop-conflict.db"
    owner = writer(path)
    stop = drained_stop(7)
    assert owner.run(stop).recorded
    other = compose_orderly_observation_stop("run-two", stop.proof)
    with pytest.raises(ValueError, match="conflicts"):
        owner.run(other)
    owner = writer(path)
    owner.run(OpenHardCrashInterruption())
    with pytest.raises(ValueError, match="open interruption"):
        owner.run(drained_stop(8))


@settings(max_examples=20, deadline=None)
@given(st.integers(min_value=0, max_value=99))
def test_orderly_stop_requires_at_least_the_durable_watermark(second):
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as directory:
        path = Path(directory) / "stop-boundary.db"
        owner = writer(path)
        owner.run(ContinuityWatermarkWrite(instant(second + 1)))
        with pytest.raises(ValueError, match="precedes"):
            owner.run(drained_stop(second))
        owner = writer(path)
        assert owner.run(drained_stop(second + 1)).recorded
        owner.close()
        reopened = writer(path)
        assert reopened.run(OpenHardCrashInterruption()).start_at == instant(second + 1)
        reopened.close()


def test_closure_is_durable_exact_replay_and_rejects_different_intake(tmp_path):
    path = tmp_path / "close.db"
    owner = writer(path)
    owner.run(ContinuityWatermarkWrite(instant(4)))
    opening = owner.run(OpenHardCrashInterruption())
    candidate = CloseProcessInterruption(opening, intake(6, 7))
    assert owner.run(candidate).closed
    assert not owner.run(candidate).closed
    with pytest.raises(ValueError, match="different|conflict"):
        owner.run(CloseProcessInterruption(opening, intake(6, 7, "other")))
    owner.close()
    with closing(connect(path, autocommit=True)) as connection:
        assert tuple(
            connection.execute(
                "SELECT start_at, closed_at, closed_cycle_id, open_slot FROM process_interruptions_v1"
            )
        ) == ((instant(4), instant(7), 6, None),)


def test_failed_closure_rolls_back_and_unknown_start_can_close(tmp_path):
    path = tmp_path / "rollback.db"
    owner = writer(path)
    opening = owner.run(OpenHardCrashInterruption())
    candidate = CloseProcessInterruption(opening, intake(6, 7))

    def fail_after_close(connection):
        candidate(connection)
        raise RuntimeError("rollback")

    with pytest.raises(RuntimeError, match="rollback"):
        owner.run(fail_after_close)
    assert rows(path) == ((opening.interruption_id, None, 1),)
    owner = writer(path)
    assert owner.run(candidate).closed
    owner.close()


def test_old_closure_cannot_replay_while_a_new_interruption_is_open(tmp_path):
    path = tmp_path / "new-gap.db"
    owner = writer(path)
    owner.run(ContinuityWatermarkWrite(instant(4)))
    first = owner.run(OpenHardCrashInterruption())
    old_close = CloseProcessInterruption(first, intake(6, 7))
    assert owner.run(old_close).closed
    owner.run(ContinuityWatermarkWrite(instant(8)))
    newer = owner.run(OpenHardCrashInterruption())
    with pytest.raises(ValueError, match="another open gap"):
        owner.run(old_close)
    owner.close()
    assert rows(path) == (
        (first.interruption_id, instant(4), None),
        (newer.interruption_id, instant(8), 1),
    )


@settings(max_examples=20, deadline=None)
@given(st.integers(min_value=0, max_value=100))
def test_closure_requires_intake_after_known_opening(second):
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as directory:
        owner = writer(Path(directory) / "boundary.db")
        owner.run(ContinuityWatermarkWrite(instant(second)))
        opening = owner.run(OpenHardCrashInterruption())
        with pytest.raises(ValueError):
            owner.run(CloseProcessInterruption(opening, intake(6, second)))
        assert owner.run(CloseProcessInterruption(opening, intake(6, second + 1))).closed
        owner.close()


def test_hard_crash_opening_uses_last_durable_watermark_and_replays(tmp_path):
    path = tmp_path / "interruption.db"
    owner = writer(path)
    owner.run(ContinuityWatermarkWrite(instant(4)))
    first = owner.run(OpenHardCrashInterruption())
    assert first.start_at == instant(4) and first.opened
    assert owner.run(OpenHardCrashInterruption()).opened is False
    owner.close()
    assert rows(path) == ((first.interruption_id, instant(4), 1),)


def test_missing_watermark_stays_unknown_even_if_later_watermark_appears(tmp_path):
    path = tmp_path / "unknown.db"
    owner = writer(path)
    first = owner.run(OpenHardCrashInterruption())
    assert first.start_at is None and first.opened
    owner.run(ContinuityWatermarkWrite(instant(5)))
    replay = owner.run(OpenHardCrashInterruption())
    assert replay.interruption_id == first.interruption_id
    assert replay.start_at is None and not replay.opened
    assert rows(path) == ((first.interruption_id, None, 1),)
    owner.close()


def test_invalid_stored_watermark_rejects_without_opening(tmp_path):
    path = tmp_path / "invalid-watermark.db"
    owner = writer(path)
    owner.run(
        lambda connection: connection.execute(
            "INSERT INTO continuity_watermark_v1 VALUES (1, 'bad')"
        ).close()
    )
    with pytest.raises((TypeError, ValueError)):
        owner.run(OpenHardCrashInterruption())
    owner.close()
    assert rows(path) == ()


def test_schema_rejects_a_row_that_is_neither_open_nor_closed(tmp_path):
    path = tmp_path / "malformed.db"
    owner = writer(path)
    with pytest.raises(IntegrityError):
        owner.run(
            lambda connection: connection.execute(
                "INSERT INTO process_interruptions_v1 (start_at) VALUES (?)",
                (instant(4),),
            ).close()
        )
    assert rows(path) == ()


@settings(max_examples=20, deadline=None)
@given(st.integers(min_value=0, max_value=100))
def test_generated_watermark_is_never_shifted_forward_on_restart(second):
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as directory:
        path = Path(directory) / "generated.db"
        owner = writer(path)
        owner.run(ContinuityWatermarkWrite(instant(second)))
        first = owner.run(OpenHardCrashInterruption())
        owner.run(ContinuityWatermarkWrite(instant(second + 1)))
        owner.close()
        reopened = writer(path)
        replay = reopened.run(OpenHardCrashInterruption())
        reopened.close()
        assert replay.interruption_id == first.interruption_id
        assert replay.start_at == instant(second)
        assert not replay.opened


async def test_gate_waits_for_matched_commit_and_retries_after_failure(tmp_path):
    path = tmp_path / "gate.db"

    def setup():
        owner = writer(path)
        owner.run(ContinuityWatermarkWrite(instant(4)))
        owner.close()

    await asyncio.to_thread(setup)
    entered, release = Event(), Event()
    fail_once = [True]

    class HeldFailingWriter(SQLiteTransactionWriter):
        def run(self, operation):
            if fail_once[0]:
                fail_once[0] = False

                def failing(connection):
                    operation(connection)
                    entered.set()
                    assert release.wait(5)
                    raise RuntimeError("injected startup rollback")

                return super().run(failing)
            return super().run(operation)

    host = SQLiteWriterHost(partial(HeldFailingWriter, path, busy_timeout_ms=0))
    gate = StartupInterruptionGate()
    try:
        async with host.exclusive():
            with pytest.raises(RuntimeError, match="not durable"):
                gate.require_durable_opening()
            first = gate.dispatch(host)
            assert await asyncio.to_thread(entered.wait, 5)
            assert not gate.ready
            with pytest.raises(RuntimeError, match="already dispatched"):
                gate.dispatch(host)
            with pytest.raises(RuntimeError, match="not durable"):
                gate.require_durable_opening()
            release.set()
            failed = await host.wait(first)
            assert isinstance(failed.error, RuntimeError)
            gate.settle(host, first, failed)
            assert not gate.ready
            assert await asyncio.to_thread(rows, path) == ()
            retry = gate.dispatch(host, retry_failed=True)
            committed = await host.wait(retry)
            assert committed.error is None
            gate.settle(host, retry, committed)
            assert gate.ready
            assert gate.require_durable_opening().start_at == instant(4)
            with pytest.raises(RuntimeError, match="ready"):
                gate.dispatch(host)
    finally:
        release.set()
        await host.aclose()


async def test_gate_reconciles_postcommit_lost_ack_with_same_opening(tmp_path):
    path = tmp_path / "lost-ack.db"

    def setup():
        owner = writer(path)
        owner.run(ContinuityWatermarkWrite(instant(4)))
        owner.close()

    await asyncio.to_thread(setup)
    lose_ack = [True]

    class LostAckWriter(SQLiteTransactionWriter):
        def run(self, operation):
            result = super().run(operation)
            if lose_ack[0]:
                lose_ack[0] = False
                self.close()
                raise RuntimeError("startup COMMIT acknowledgement lost")
            return result

    host = SQLiteWriterHost(partial(LostAckWriter, path, busy_timeout_ms=0))
    gate = StartupInterruptionGate()
    try:
        async with host.exclusive():
            first = gate.dispatch(host)
            uncertain = await host.wait(first)
            assert isinstance(uncertain.error, RuntimeError)
            gate.settle(host, first, uncertain)
            assert not gate.ready
            existing = await asyncio.to_thread(rows, path)
            assert existing == ((1, instant(4), 1),)
            retry = gate.dispatch(host, retry_failed=True)
            replayed = await host.wait(retry)
            assert replayed.error is None and replayed.value.opened is False
            gate.settle(host, retry, replayed)
            assert gate.require_durable_opening().interruption_id == 1
            assert await asyncio.to_thread(rows, path) == existing
    finally:
        await host.aclose()


async def test_closure_gate_waits_for_commit_and_replays_after_lost_ack(tmp_path):
    path = tmp_path / "closure-gate.db"

    def setup():
        owner = writer(path)
        owner.run(ContinuityWatermarkWrite(instant(4)))
        owner.close()

    await asyncio.to_thread(setup)
    lose_close_ack = [True]

    class LostCloseAckWriter(SQLiteTransactionWriter):
        def run(self, operation):
            result = super().run(operation)
            if lose_close_ack[0] and isinstance(
                getattr(result, "value", None), ProcessInterruptionClosure
            ):
                lose_close_ack[0] = False
                self.close()
                raise RuntimeError("closure COMMIT acknowledgement lost")
            return result

    host = SQLiteWriterHost(partial(LostCloseAckWriter, path, busy_timeout_ms=0))
    gate = StartupInterruptionGate()
    snapshot = intake(6, 7)
    try:
        async with host.exclusive():
            with pytest.raises(RuntimeError, match="not durable"):
                gate.require_durable_closure()
            opening_attempt = gate.dispatch(host)
            opening_done = await host.wait(opening_attempt)
            gate.settle(host, opening_attempt, opening_done)
            first = gate.dispatch_close(host, snapshot)
            uncertain = await host.wait(first)
            assert isinstance(uncertain.error, RuntimeError)
            gate.settle_close(host, first, uncertain)
            with pytest.raises(RuntimeError, match="not durable"):
                gate.require_durable_closure()
            after = HistoryInterval(instant(7), instant(8), True, True)
            read = gate.history_read(after, metadata_trustworthy=True)
            read_attempt = host.dispatch(
                "process_interruption",
                lambda connection: TransactionResult(read(connection), False),
                write_pending=False,
                retry_failed=True,
            )
            read_done = await host.wait(read_attempt)
            assert read_done.error is None
            host.settle(read_attempt, read_done, retained=False)
            assert read_done.value.reasons == ("process_interruption",)
            retry = gate.dispatch_close(host, snapshot, retry_failed=True)
            done = await host.wait(retry)
            assert done.error is None and not done.value.closed
            gate.settle_close(host, retry, done)
            assert gate.require_durable_closure().closed_at == instant(7)
            with pytest.raises(RuntimeError, match="ready"):
                gate.dispatch_close(host, snapshot)
    finally:
        await host.aclose()


async def test_process_coverage_stays_incomplete_until_matched_closure(tmp_path):
    path = tmp_path / "coverage.db"

    def setup():
        owner = writer(path)
        owner.run(ContinuityWatermarkWrite(instant(4)))
        owner.close()

    await asyncio.to_thread(setup)
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    gate = StartupInterruptionGate()
    before = HistoryInterval(instant(4), instant(6), True, True)
    after = HistoryInterval(instant(7), instant(8), True, True)
    try:
        async with host.exclusive():
            with pytest.raises(RuntimeError, match="not durable"):
                gate.assess_process_coverage(before, metadata_trustworthy=True)
            opening_attempt = gate.dispatch(host)
            opening_done = await host.wait(opening_attempt)
            gate.settle(host, opening_attempt, opening_done)
            assert (
                gate.assess_process_coverage(before, metadata_trustworthy=True).status
                == "incomplete"
            )
            assert (
                gate.assess_process_coverage(after, metadata_trustworthy=True).status
                == "incomplete"
            )
            close_attempt = gate.dispatch_close(host, intake(6, 7))
            close_done = await host.wait(close_attempt)
            gate.settle_close(host, close_attempt, close_done)
            assert gate.assess_process_coverage(before, metadata_trustworthy=True).reasons == (
                "process_interruption",
            )
            assert (
                gate.assess_process_coverage(after, metadata_trustworthy=True).status == "complete"
            )
            assert gate.assess_process_coverage(after, metadata_trustworthy=False).reasons == (
                "continuity_metadata_unknown",
            )
    finally:
        await host.aclose()


async def test_unknown_opening_boundary_remains_unknown_before_closure(tmp_path):
    path = tmp_path / "unknown-coverage.db"
    await asyncio.to_thread(lambda: writer(path).close())
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    gate = StartupInterruptionGate()
    before = HistoryInterval(instant(4), instant(6), True, True)
    after = HistoryInterval(instant(7), instant(8), True, True)
    try:
        async with host.exclusive():
            opening_attempt = gate.dispatch(host)
            opening_done = await host.wait(opening_attempt)
            gate.settle(host, opening_attempt, opening_done)
            assert gate.assess_process_coverage(before, metadata_trustworthy=True).reasons == (
                "continuity_metadata_unknown",
            )
            close_attempt = gate.dispatch_close(host, intake(6, 7))
            close_done = await host.wait(close_attempt)
            gate.settle_close(host, close_attempt, close_done)
            assert gate.assess_process_coverage(before, metadata_trustworthy=True).reasons == (
                "continuity_metadata_unknown",
            )
            assert (
                gate.assess_process_coverage(after, metadata_trustworthy=True).status == "complete"
            )
    finally:
        await host.aclose()


async def test_history_read_keeps_gaps_from_prior_restarts(tmp_path):
    path = tmp_path / "history.db"

    def setup():
        owner = writer(path)
        owner.run(ContinuityWatermarkWrite(instant(4)))
        first = owner.run(OpenHardCrashInterruption())
        owner.run(CloseProcessInterruption(first, intake(6, 7)))
        owner.run(ContinuityWatermarkWrite(instant(8)))
        second = owner.run(OpenHardCrashInterruption())
        owner.run(CloseProcessInterruption(second, intake(7, 11)))
        owner.run(ContinuityWatermarkWrite(instant(12)))
        owner.close()

    await asyncio.to_thread(setup)
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    gate = StartupInterruptionGate()
    try:
        async with host.exclusive():
            with pytest.raises(RuntimeError, match="not durable"):
                gate.history_read(
                    HistoryInterval(instant(5), instant(6), True, True),
                    metadata_trustworthy=True,
                )
            opening_attempt = gate.dispatch(host)
            opening_done = await host.wait(opening_attempt)
            gate.settle(host, opening_attempt, opening_done)

            async def coverage(start, end):
                operation = gate.history_read(
                    HistoryInterval(instant(start), instant(end), True, True),
                    metadata_trustworthy=True,
                )
                attempt = host.dispatch(
                    "process_interruption",
                    lambda connection: TransactionResult(operation(connection), False),
                    write_pending=False,
                )
                completion = await host.wait(attempt)
                assert completion.error is None
                host.settle(attempt, completion, retained=False)
                return completion.value

            assert (await coverage(5, 6)).reasons == ("process_interruption",)
            assert (await coverage(9, 10)).reasons == ("process_interruption",)
            assert (await coverage(7, 7)).status == "complete"
            assert (await coverage(12, 13)).reasons == ("process_interruption",)
    finally:
        await host.aclose()


async def test_gate_orders_open_close_drain_and_stop(tmp_path):
    path = tmp_path / "lifecycle-gate.db"

    def setup():
        owner = writer(path)
        owner.run(ContinuityWatermarkWrite(instant(4)))
        owner.close()

    await asyncio.to_thread(setup)
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    gate = StartupInterruptionGate()
    inventory = AccountingInventory()
    request = HistoryInterval(instant(8), instant(9), True, True)
    try:
        async with host.exclusive():
            with pytest.raises(RuntimeError, match="closure"):
                gate.begin_orderly_drain(inventory, "run-one", instant(8))
            first = gate.dispatch(host)
            gate.settle(host, first, await host.wait(first))
            with pytest.raises(RuntimeError, match="closure"):
                gate.begin_orderly_drain(inventory, "run-one", instant(8))
            close = gate.dispatch_close(host, intake(6, 7))
            gate.settle_close(host, close, await host.wait(close))
            assert (
                gate.assess_process_coverage(request, metadata_trustworthy=True).status
                == "complete"
            )
            with pytest.raises(ValueError, match="before durable closure"):
                gate.begin_orderly_drain(inventory, "run-one", instant(6))
            with pytest.raises(ValueError, match="Instant must"):
                gate.begin_orderly_drain(inventory, "run-one", "0")
            barrier = gate.begin_orderly_drain(inventory, "run-one", instant(8))
            assert barrier.observed_at == instant(8)
            with pytest.raises(RuntimeError, match="drain"):
                gate.history_read(request, metadata_trustworthy=True)
            with pytest.raises(RuntimeError, match="not durable"):
                gate.require_durable_stop()
            attempt = gate.dispatch_stop(host, inventory_complete=True, producer_blocked_at=None)
            done = await host.wait(attempt)
            assert done.error is None and done.value.recorded
            gate.settle_stop(host, attempt, done)
            assert gate.require_durable_stop().stopped_at == instant(8)
            with pytest.raises(RuntimeError, match="ready"):
                gate.dispatch_stop(host, inventory_complete=True, producer_blocked_at=None)
            with pytest.raises(RuntimeError, match="frozen"):
                inventory.register("fact")
    finally:
        await host.aclose()

    def reopen():
        reopened = writer(path)
        result = reopened.run(OpenHardCrashInterruption())
        reopened.close()
        return result

    assert (await asyncio.to_thread(reopen)).start_at == instant(8)


async def test_gate_stop_reconciles_lost_commit_ack(tmp_path):
    path = tmp_path / "stop-lost-ack.db"

    def setup():
        owner = writer(path)
        owner.run(ContinuityWatermarkWrite(instant(4)))
        owner.close()

    await asyncio.to_thread(setup)
    lose_stop_ack = [True]

    class LostStopAckWriter(SQLiteTransactionWriter):
        def run(self, operation):
            result = super().run(operation)
            if lose_stop_ack[0] and isinstance(
                getattr(result, "value", None), OrderlyObservationStopResult
            ):
                lose_stop_ack[0] = False
                self.close()
                raise RuntimeError("stop COMMIT acknowledgement lost")
            return result

    host = SQLiteWriterHost(partial(LostStopAckWriter, path, busy_timeout_ms=0))
    gate = StartupInterruptionGate()
    inventory = AccountingInventory()
    try:
        async with host.exclusive():
            opening = gate.dispatch(host)
            gate.settle(host, opening, await host.wait(opening))
            closure = gate.dispatch_close(host, intake(6, 7))
            gate.settle_close(host, closure, await host.wait(closure))
            gate.begin_orderly_drain(inventory, "run-one", instant(8))
            first = gate.dispatch_stop(host, inventory_complete=True, producer_blocked_at=None)
            uncertain = await host.wait(first)
            assert isinstance(uncertain.error, RuntimeError)
            gate.settle_stop(host, first, uncertain)
            with pytest.raises(RuntimeError, match="not durable"):
                gate.require_durable_stop()

            def stored_stop():
                with closing(connect(path, autocommit=True)) as connection:
                    return tuple(
                        connection.execute("SELECT stopped_at FROM orderly_observation_stops_v1")
                    )

            assert await asyncio.to_thread(stored_stop) == ((instant(8),),)
            with pytest.raises(RuntimeError, match="not complete"):
                gate.dispatch_stop(
                    host,
                    inventory_complete=False,
                    producer_blocked_at=None,
                    retry_failed=True,
                )
            retry = gate.dispatch_stop(
                host, inventory_complete=True, producer_blocked_at=None, retry_failed=True
            )
            replayed = await host.wait(retry)
            assert replayed.error is None and not replayed.value.recorded
            gate.settle_stop(host, retry, replayed)
            assert gate.require_durable_stop().stopped_at == instant(8)
            assert await asyncio.to_thread(stored_stop) == ((instant(8),),)
    finally:
        await host.aclose()


@settings(max_examples=10, deadline=None)
@given(
    st.integers(min_value=0, max_value=25),
    st.integers(min_value=0, max_value=25),
)
def test_orderly_drain_closes_all_historical_intervals(first, second):
    from tempfile import TemporaryDirectory

    async def scenario(path):
        def setup():
            owner = writer(path)
            owner.run(ContinuityWatermarkWrite(instant(4)))
            owner.close()

        await asyncio.to_thread(setup)
        host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
        gate = StartupInterruptionGate()
        try:
            async with host.exclusive():
                opening = gate.dispatch(host)
                gate.settle(host, opening, await host.wait(opening))
                closure = gate.dispatch_close(host, intake(6, 7))
                gate.settle_close(host, closure, await host.wait(closure))
                gate.begin_orderly_drain(AccountingInventory(), "run-one", instant(8))
                request = HistoryInterval(
                    instant(min(first, second)), instant(max(first, second)), True, True
                )
                with pytest.raises(RuntimeError, match="during orderly drain"):
                    gate.history_read(request, metadata_trustworthy=True)
        finally:
            await host.aclose()

    with TemporaryDirectory() as directory:
        asyncio.run(scenario(Path(directory) / "drain-read.db"))


@settings(max_examples=20, deadline=None)
@given(st.integers(min_value=0, max_value=95))
def test_history_read_preserves_both_closed_gap_endpoints(second):
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as directory:
        owner = writer(Path(directory) / "history-boundary.db")
        owner.run(ContinuityWatermarkWrite(instant(second)))
        first = owner.run(OpenHardCrashInterruption())
        owner.run(CloseProcessInterruption(first, intake(6, second + 1)))
        owner.run(ContinuityWatermarkWrite(instant(second + 3)))
        current = owner.run(OpenHardCrashInterruption())
        complete = ObservationCoverage("complete", (), None)

        def read(request):
            return owner.run(
                ReadProcessInterruptionCoverage(request, current, None, complete, True)
            )

        at_open = HistoryInterval(instant(second), instant(second), True, True)
        at_close = HistoryInterval(instant(second + 1), instant(second + 1), True, True)
        assert read(at_open).reasons == ("process_interruption",)
        assert read(at_close).status == "complete"
        owner.close()


def test_history_read_rejects_stale_gate_when_newer_gap_is_open(tmp_path):
    path = tmp_path / "stale-history.db"
    owner = writer(path)
    owner.run(ContinuityWatermarkWrite(instant(4)))
    old = owner.run(OpenHardCrashInterruption())
    old_closure = owner.run(CloseProcessInterruption(old, intake(6, 7)))
    owner.run(ContinuityWatermarkWrite(instant(8)))
    owner.run(OpenHardCrashInterruption())
    read = ReadProcessInterruptionCoverage(
        HistoryInterval(instant(7), instant(7), True, True),
        old,
        old_closure,
        ObservationCoverage("complete", (), None),
        True,
    )
    assert owner.run(read).reasons == ("continuity_metadata_unknown",)
    owner.close()


def test_history_read_does_not_skip_malformed_out_of_range_metadata(tmp_path):
    path = tmp_path / "malformed-history.db"
    owner = writer(path)
    current = owner.run(OpenHardCrashInterruption())
    owner.run(
        lambda connection: connection.execute(
            """INSERT INTO process_interruptions_v1
               (start_at, closed_at, closed_cycle_id) VALUES ('z', 'zz', 9)"""
        ).close()
    )
    read = ReadProcessInterruptionCoverage(
        HistoryInterval(instant(7), instant(8), True, True),
        current,
        None,
        ObservationCoverage("complete", (), None),
        True,
    )
    read_result = owner.run(read)
    assert read_result.reasons == ("continuity_metadata_unknown",)
    owner.close()
