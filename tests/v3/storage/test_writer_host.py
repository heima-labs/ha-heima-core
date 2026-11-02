"""Real dedicated-worker transactions, matched receipts, cancellation and CA4-110."""

import asyncio
from contextlib import closing
from dataclasses import FrozenInstanceError
from functools import partial
from sqlite3 import OperationalError, connect
from threading import Event, get_ident

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.persistence_health import PersistenceHealth
from custom_components.heima.v3.storage.sqlite_cycle_batch import prepare_cycle_batch_schema
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.writer_host import (
    SQLiteWriterHost,
    TransactionResult,
    WriterAttempt,
    WriterCompletion,
)
from tests.v3.runtime.test_fact_retry_queue import RESERVE, item, queue
from tests.v3.storage.test_sqlite_cycle_batch import batch
from tests.v3.storage.test_sqlite_cycle_batch import read as read_cycle
from tests.v3.storage.test_sqlite_transactions import faulty_connection


def database(path):
    with closing(connect(path, autocommit=True)) as c:
        c.execute("CREATE TABLE facts (id INTEGER PRIMARY KEY)")


def read(path):
    with closing(connect(path, autocommit=True)) as c:
        return tuple(c.execute("SELECT id FROM facts ORDER BY id"))


def host(path):
    return SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))


def insert(n):
    def operation(c):
        c.execute("INSERT INTO facts VALUES (?)", (n,)).close()
        return TransactionResult(n, True)

    return operation


async def wait_started(event):
    async def ready():
        while not event.is_set():
            await asyncio.sleep(0)

    await asyncio.wait_for(ready(), 3)


async def finish(h, a, retained=False):
    result = await h.wait(a)
    outcome = h.settle(a, result, retained=retained)
    return result, outcome


@pytest.mark.asyncio
async def test_settled_mutating_outcomes_notify_without_reads(tmp_path):
    path = tmp_path / "health-outcomes.db"
    database(path)
    h = host(path)
    seen = []
    unsubscribe = h.listen_outcome(seen.append)
    try:
        async with h.exclusive():
            attempt = h.dispatch("facts", insert(1), write_pending=True)
            await finish(h, attempt)
        async with h.exclusive():
            attempt = h.dispatch(
                "facts", lambda _connection: TransactionResult(None, False), write_pending=False
            )
            await finish(h, attempt)
        assert [(item.kind, item.outcome) for item in seen] == [("facts", "committed")]
        assert seen[0].retained is False
        unsubscribe()
        async with h.exclusive():
            attempt = h.dispatch("facts", insert(2), write_pending=True)
            await finish(h, attempt)
        assert len(seen) == 1
    finally:
        await h.aclose()


@pytest.mark.asyncio
async def test_outcome_listener_failure_does_not_strand_writer(tmp_path, caplog):
    path = tmp_path / "health-listener.db"
    database(path)
    h = host(path)

    def fail(_outcome):
        raise RuntimeError("observer failure")

    h.listen_outcome(fail)
    try:
        async with h.exclusive():
            attempt = h.dispatch("facts", insert(1), write_pending=True)
            await finish(h, attempt)
        async with h.exclusive():
            attempt = h.dispatch("facts", insert(2), write_pending=True)
            await finish(h, attempt)
        assert read(path) == ((1,), (2,))
        assert "Writer outcome listener failed" in caplog.text
    finally:
        await h.aclose()


@pytest.mark.asyncio
async def test_exclusive_cancelled_owner_settles_before_next_owner(tmp_path):
    path = tmp_path / "exclusive-cancel.db"
    database(path)
    h = host(path)
    entered, release = Event(), Event()

    def held(connection):
        entered.set()
        assert release.wait(5)
        return insert(1)(connection)

    async def cancelled_owner():
        async with h.exclusive():
            attempt = h.dispatch("facts", held, write_pending=True)
            await h.wait(attempt)
            # Simulate cancellation before the owner can acknowledge its receipt.

    try:
        first = asyncio.create_task(cancelled_owner())
        await wait_started(entered)
        first.cancel()
        second_started = asyncio.Event()

        async def next_owner():
            async with h.exclusive():
                second_started.set()
                attempt = h.dispatch("facts", insert(2), write_pending=True)
                result = await h.wait(attempt)
                h.settle(attempt, result, retained=False)

        second = asyncio.create_task(next_owner())
        await asyncio.sleep(0)
        assert not second_started.is_set()
        first.cancel()
        await asyncio.sleep(0)
        assert not second_started.is_set()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await first
        await asyncio.wait_for(second, 5)
        assert read(path) == ((1,), (2,))
        assert h.active is None
    finally:
        release.set()
        await h.aclose()


@pytest.mark.asyncio
async def test_exclusive_rethrows_cancellation_during_normal_exit_after_settlement(
    tmp_path, monkeypatch
):
    path = tmp_path / "exclusive-exit-cancel.db"
    database(path)
    h = host(path)
    entered, release = Event(), Event()
    waiting = asyncio.Event()
    original_wait = h.wait

    async def observed_wait(attempt):
        waiting.set()
        return await original_wait(attempt)

    monkeypatch.setattr(h, "wait", observed_wait)

    def held(connection):
        entered.set()
        assert release.wait(5)
        return insert(1)(connection)

    async def owner():
        async with h.exclusive():
            h.dispatch("facts", held, write_pending=True)

    try:
        task = asyncio.create_task(owner())
        await asyncio.wait_for(waiting.wait(), 3)
        await wait_started(entered)
        task.cancel()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, 5)
        assert h.active is None
        assert read(path) == ((1,),)
        async with h.exclusive():
            attempt = h.dispatch("facts", insert(2), write_pending=True)
            completion = await h.wait(attempt)
            h.settle(attempt, completion, retained=False)
        assert read(path) == ((1,), (2,))
    finally:
        release.set()
        await h.aclose()


@pytest.mark.asyncio
async def test_exclusive_abandoned_failed_write_is_retained(tmp_path, monkeypatch):
    path = tmp_path / "exclusive-failed.db"
    database(path)
    h = host(path)
    entered, release = Event(), Event()
    outcomes = []
    original_settle = h.settle

    def record(attempt, completion, *, retained):
        outcome = original_settle(attempt, completion, retained=retained)
        outcomes.append(outcome)
        return outcome

    monkeypatch.setattr(h, "settle", record)

    def fail(_connection):
        entered.set()
        assert release.wait(5)
        raise OSError("failed worker")

    async def abandoned_owner():
        async with h.exclusive():
            attempt = h.dispatch("facts", fail, write_pending=True)
            await h.wait(attempt)

    try:
        task = asyncio.create_task(abandoned_owner())
        await wait_started(entered)
        task.cancel()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert len(outcomes) == 1
        assert outcomes[0].outcome == "uncertain"
        assert outcomes[0].retained is True
        assert h.active is None
    finally:
        release.set()
        await h.aclose()


@pytest.mark.asyncio
async def test_exclusive_rejects_an_unsettled_raw_attempt_with_original_error(tmp_path):
    path = tmp_path / "exclusive-misuse.db"
    database(path)
    h = host(path)
    try:
        async with h.exclusive():
            attempt = h.dispatch("facts", insert(1), write_pending=True)
            completion = await h.wait(attempt)

            async def outside_lease():
                with pytest.raises(RuntimeError) as rejected:
                    h.dispatch("facts", insert(2), write_pending=True)
                assert str(rejected.value) == "Writer host already has an unsettled attempt"

            await asyncio.create_task(outside_lease())
            assert h.active is attempt
            h.settle(attempt, completion, retained=False)
    finally:
        await h.aclose()


@pytest.mark.asyncio
async def test_shared_writer_requires_lease_for_every_dispatch(tmp_path):
    path = tmp_path / "shared-writer.db"
    database(path)
    h = host(path)
    try:
        with pytest.raises(RuntimeError, match="requires the host exclusive section"):
            h.dispatch("facts", insert(1), write_pending=True)
        async with h.exclusive():
            attempt = h.dispatch("facts", insert(1), write_pending=True)
            completion = await h.wait(attempt)
            h.settle(attempt, completion, retained=False)
        assert read(path) == ((1,),)
    finally:
        await h.aclose()


async def test_worker_owns_connection_and_commit_publishes_original_result(tmp_path):
    path = tmp_path / "host.db"
    database(path)
    owner_thread = get_ident()
    threads = []

    def factory():
        threads.append(get_ident())
        return SQLiteTransactionWriter(path, busy_timeout_ms=0)

    h = SQLiteWriterHost(factory)
    try:
        async with h.exclusive():

            def operation(c):
                threads.append(get_ident())
                c.execute("INSERT INTO facts VALUES (1)").close()
                assert read(path) == ()
                return TransactionResult((1,), True)

            a = h.dispatch("facts", operation, write_pending=True)
            assert h.active is a
            result = await h.wait(a)
            assert result.value == (1,) and result.error is None
            assert read(path) == ((1,),)
            assert threads[0] == threads[1] != owner_thread
            assert threads[0] in {thread.ident for thread in h._executor._threads}
            outcome = h.settle(a, result, retained=True)
            assert (
                outcome.kind == "facts"
                and outcome.outcome == "committed"
                and outcome.retained is True
            )
            assert h.active is None
    finally:
        await h.aclose()


async def test_busy_is_unsettled_attempt_not_only_running_transaction(tmp_path):
    path = tmp_path / "host.db"
    database(path)
    h = host(path)
    try:
        async with h.exclusive():
            a = h.dispatch("facts", insert(1), write_pending=True)
            result = await h.wait(a)
            with pytest.raises(RuntimeError, match="Writer host already has an unsettled attempt"):
                h.dispatch("facts", insert(2), write_pending=True)
            with pytest.raises(RuntimeError):
                await h.aclose()
            assert read(path) == ((1,),)
            h.settle(a, result, retained=False)
        async with h.exclusive():
            b = h.dispatch("facts", insert(2), write_pending=True)
            await finish(h, b)
        assert read(path) == ((1,), (2,))
    finally:
        await h.aclose()


async def test_cancelled_waiter_does_not_cancel_worker_or_lose_attempt(tmp_path):
    path = tmp_path / "host.db"
    database(path)
    h = host(path)
    started = Event()
    release = Event()

    def operation(c):
        started.set()
        if not release.wait(3):
            raise TimeoutError("test worker release")
        c.execute("INSERT INTO facts VALUES (1)").close()
        return TransactionResult(1, True)

    try:
        async with h.exclusive():
            a = h.dispatch("facts", operation, write_pending=True)
            waiter = asyncio.create_task(h.wait(a))
            try:
                # Loop remains responsive while its one SQLite worker is blocked.
                await wait_started(started)
                waiter.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await waiter
                assert h.active is a
                assert not a._future.cancelled()
                assert read(path) == ()
                release.set()
                result = await asyncio.wait_for(h.wait(a), 3)
                assert result.error is None and result.value == 1
                assert read(path) == ((1,),)
                assert h.settle(a, result, retained=False).outcome == "committed"
            finally:
                release.set()
                if h.active is not None:
                    await finish(h, a)
    finally:
        await h.aclose()


@pytest.mark.parametrize("write_pending", [False, True])
async def test_setup_failure_is_outcome_only_for_pending_durable_write(tmp_path, write_pending):
    calls = []

    def factory():
        calls.append(1)
        raise OperationalError("setup unavailable")

    h = SQLiteWriterHost(factory)
    try:
        async with h.exclusive():
            a = h.dispatch("facts", insert(1), write_pending=write_pending)
            result, outcome = await finish(h, a, retained=True)
            assert isinstance(result.error, OperationalError)
            assert result.value is None
            if write_pending:
                assert outcome.outcome == "failed" and outcome.retained is True
            else:
                assert outcome is None
            # Already-failed refusals never invoke setup or count as a new failure.
            for _ in range(3):
                a = h.dispatch("facts", insert(1), write_pending=True)
                result, outcome = await finish(h, a, retained=True)
                assert result.error is not None and outcome is None
            assert calls == [1]
    finally:
        await h.aclose()


@pytest.mark.parametrize("write_pending", [False, True])
async def test_failed_transaction_rolls_back_and_counts_uncertain_conservatively(
    tmp_path, write_pending
):
    path = tmp_path / "host.db"
    database(path)
    h = host(path)
    try:
        async with h.exclusive():

            def failing(c):
                if write_pending:
                    c.execute("INSERT INTO facts VALUES (1)").close()
                else:
                    c.execute("SELECT COUNT(*) FROM facts").close()
                raise OperationalError("write fault")

            a = h.dispatch("facts", failing, write_pending=write_pending)
            result, outcome = await finish(h, a, retained=False)
            assert result.value is None and isinstance(result.error, OperationalError)
            assert read(path) == ()
            if write_pending:
                assert outcome.outcome == "uncertain" and outcome.retained is False
            else:
                assert outcome is None
            a = h.dispatch("facts", insert(2), write_pending=True, retry_failed=True)
            result, outcome = await finish(h, a)
            assert result.error is None and outcome.outcome == "committed"
            assert read(path) == ((2,),)
    finally:
        await h.aclose()


@pytest.mark.parametrize("mutated", [False, True])
@pytest.mark.parametrize("write_pending", [False, True])
async def test_mutating_commit_vs_successful_noop_decision_table(tmp_path, mutated, write_pending):
    path = tmp_path / "host.db"
    database(path)
    h = host(path)
    try:
        async with h.exclusive():

            def operation(c):
                if mutated:
                    c.execute("INSERT INTO facts VALUES (1)").close()
                else:
                    assert c.execute("SELECT COUNT(*) FROM facts").fetchone() == (0,)
                return TransactionResult(1, mutated)

            a = h.dispatch("facts", operation, write_pending=write_pending)
            result, outcome = await finish(h, a)
            if mutated and not write_pending:
                assert isinstance(result.error, ValueError) and outcome is None
                assert read(path) == ()
            else:
                assert result.error is None
                assert (outcome is not None) is mutated
                if mutated:
                    assert outcome.outcome == "committed"
    finally:
        await h.aclose()


async def test_uncertain_actual_commit_reconciles_without_clearing_health_by_noop(
    tmp_path, monkeypatch
):
    path = tmp_path / "host.db"
    with closing(connect(path, autocommit=True)) as c:
        c.execute("CREATE TABLE IF NOT EXISTS dummy (id INTEGER)")
    # Stage the actual cycle schema off-loop via the host.
    h = host(path)
    health = PersistenceHealth(("facts",))
    try:
        async with h.exclusive():

            def stage(c):
                prepare_cycle_batch_schema(c)
                return TransactionResult(None, True)

            a = h.dispatch("facts", stage, write_pending=True)
            await finish(h, a)
            faults = {"commit_after"}
            faulty_connection(monkeypatch, faults)
        # Use a fresh host so the injected connect owns the next real transaction.
    finally:
        await h.aclose()
    h = host(path)
    op = batch()

    def operation(c):
        result = op(c)
        return TransactionResult(result, result.inserted)

    try:
        async with h.exclusive():
            a = h.dispatch("facts", operation, write_pending=True)
            result, outcome = await finish(h, a, retained=True)
            assert result.error is not None and result.outcome == "uncertain"
            assert len(read_cycle(path)[0]) == 1
            health.record(outcome)
            assert health.write_failing
            faults.clear()
            a = h.dispatch("facts", operation, write_pending=True, retry_failed=True)
            result, outcome = await finish(h, a)
            assert result.error is None and result.value.inserted is False and outcome is None
            health.record(outcome)
            assert health.write_failing
            # Losing/releasing work alone cannot invent a subsequent committed write.
            health.release_failed_work("facts")
            assert health.write_failing
            a = h.dispatch(
                "facts",
                lambda c: (
                    c.execute("INSERT INTO dummy VALUES (1)").close(),
                    TransactionResult(None, True),
                )[1],
                write_pending=True,
            )
            _, outcome = await finish(h, a)
            health.record(outcome)
            assert not health.write_failing
    finally:
        await h.aclose()


async def test_queue_ack_happens_after_matched_committed_completion(tmp_path):
    from custom_components.heima.v3.contracts.cycle_commit import CycleCommitMarker
    from custom_components.heima.v3.storage.sqlite_cycle_batch import CycleFactBatchWrite

    path = tmp_path / "host.db"
    h = host(path)
    try:
        async with h.exclusive():

            def stage(c):
                prepare_cycle_batch_schema(c)
                return TransactionResult(None, True)

            a = h.dispatch("schema", stage, write_pending=True)
            await finish(h, a)
            q = queue()
            record = item(1)
            q.admit(record)
            lease = q.lease_through(record.candidate.order)
            op = CycleFactBatchWrite(
                "run-A", CycleCommitMarker(1, record.fact.when), lease.lease.items
            )

            def operation(c):
                result = op(c)
                return TransactionResult(result, result.inserted)

            a = h.dispatch("facts", operation, write_pending=True)
            result = await h.wait(a)
            assert result.error is None and result.value.marker == op.marker
            assert q.pending_orders == (record.candidate.order,)
            assert read_cycle(path)[0][0][4] == record.encoded
            outcome = h.settle(a, result, retained=True)
            assert outcome.outcome == "committed"
            q.acknowledge(lease)
            assert q.pending_orders == ()
    finally:
        await h.aclose()


async def test_foreign_duplicate_early_and_fabricated_completions_reject(tmp_path):
    path = tmp_path / "host.db"
    database(path)
    h = host(path)
    other = host(path)
    try:
        async with h.exclusive(), other.exclusive():
            a = h.dispatch("facts", insert(1), write_pending=True)
            first = await h.wait(a)
            b = other.dispatch(
                "facts", lambda c: TransactionResult(None, False), write_pending=False
            )
            second = await other.wait(b)
            with pytest.raises(RuntimeError):
                h.settle(a, second, retained=False)
            with pytest.raises(RuntimeError):
                await h.wait(b)
            fake = object.__new__(WriterCompletion)
            for name in ("value", "error", "outcome", "_token"):
                object.__setattr__(fake, name, getattr(first, name))
            with pytest.raises(RuntimeError):
                h.settle(a, fake, retained=False)
            h.settle(a, first, retained=False)
            with pytest.raises(RuntimeError):
                h.settle(a, first, retained=False)
            with pytest.raises(RuntimeError):
                await h.wait(a)
            other.settle(b, second, retained=False)
    finally:
        await h.aclose()
        await other.aclose()


@pytest.mark.parametrize(
    "field,bad",
    [
        ("kind", ""),
        ("kind", None),
    ],
)
async def test_bad_dispatch_rejects_before_creating_active_work(tmp_path, field, bad):
    path = tmp_path / "host.db"
    database(path)
    h = host(path)
    options = dict(kind="facts", operation=insert(1), write_pending=True, retry_failed=False)
    options[field] = bad
    try:
        async with h.exclusive():
            with pytest.raises((TypeError, ValueError)):
                h.dispatch(**options)
            assert h.active is None and read(path) == ()
    finally:
        await h.aclose()


async def test_malformed_operation_result_rolls_back_before_commit(tmp_path):
    path = tmp_path / "host.db"
    database(path)
    h = host(path)
    try:
        async with h.exclusive():

            def operation(c):
                c.execute("INSERT INTO facts VALUES (1)").close()
                return None

            a = h.dispatch("facts", operation, write_pending=True)
            result, outcome = await finish(h, a)
            assert isinstance(result.error, AttributeError) and outcome.outcome == "uncertain"
            assert read(path) == ()
    finally:
        await h.aclose()


def test_factory_only_handles_and_immutable_transaction_result():
    for constructor in (WriterAttempt, WriterCompletion):
        with pytest.raises(TypeError):
            constructor()
    value = TransactionResult((1,), True)
    assert not hasattr(value, "__dict__")
    with pytest.raises(FrozenInstanceError):
        value.mutated = False


async def test_handles_are_frozen_slotted_close_is_idempotent_and_blocks_dispatch(tmp_path):
    path = tmp_path / "host.db"
    database(path)
    h = host(path)
    async with h.exclusive():
        a = h.dispatch("facts", insert(1), write_pending=True)
        result = await h.wait(a)
        for value, field in ((a, "kind"), (result, "value")):
            assert not hasattr(value, "__dict__")
            with pytest.raises(FrozenInstanceError):
                setattr(value, field, None)
        h.settle(a, result, retained=False)
    await h.aclose()
    await h.aclose()
    with pytest.raises(RuntimeError):
        h.dispatch("facts", insert(2), write_pending=True)


def test_constructor_requires_loop_and_callable():
    with pytest.raises(RuntimeError):
        SQLiteWriterHost(lambda: None)


@given(sequence=st.lists(st.booleans(), min_size=1, max_size=12))
@settings(max_examples=25, deadline=None)
def test_generated_exact_settlements_publish_once_and_keep_one_active_slot(
    sequence, tmp_path_factory
):
    async def scenario(path):
        database(path)
        h = host(path)
        expected = []
        try:
            for n, mutated in enumerate(sequence, 1):
                operation = insert(n) if mutated else lambda c: TransactionResult(None, False)
                async with h.exclusive():
                    a = h.dispatch("facts", operation, write_pending=True)
                    first = await h.wait(a)
                    second = await h.wait(a)
                    assert first is second and h.active is a
                    outcome = h.settle(a, first, retained=False)
                    assert (outcome is not None) is mutated
                    with pytest.raises(RuntimeError):
                        h.settle(a, second, retained=False)
                    if mutated:
                        expected.append((n,))
                    assert read(path) == tuple(expected)
        finally:
            await h.aclose()

    path = tmp_path_factory.mktemp("host-generated") / "host.db"
    asyncio.run(scenario(path))


async def test_early_completion_cannot_settle_while_worker_is_running(tmp_path):
    path = tmp_path / "host.db"
    database(path)
    h = host(path)
    release = Event()
    started = Event()

    def operation(c):
        started.set()
        if not release.wait(3):
            raise TimeoutError("test worker release")
        return TransactionResult(None, False)

    try:
        async with h.exclusive():
            a = h.dispatch("facts", operation, write_pending=False)
            try:
                await wait_started(started)
                fake = object.__new__(WriterCompletion)
                object.__setattr__(fake, "_token", a._token)
                with pytest.raises(RuntimeError):
                    h.settle(a, fake, retained=False)
                assert h.active is a
            finally:
                release.set()
                await finish(h, a)
    finally:
        release.set()
        await h.aclose()


async def test_host_rejects_foreign_event_loop_access(tmp_path):
    path = tmp_path / "host.db"
    database(path)
    h = host(path)

    def foreign_thread():
        async def foreign():
            with pytest.raises(RuntimeError):
                h.dispatch("facts", insert(1), write_pending=True)
            with pytest.raises(RuntimeError):
                _ = h.active
            with pytest.raises(RuntimeError):
                await h.aclose()

        asyncio.run(foreign())

    try:
        await asyncio.to_thread(foreign_thread)
        assert h.active is None and read(path) == ()
    finally:
        await h.aclose()


async def test_cancelled_close_waiter_can_rejoin_same_worker_close(tmp_path):
    path = tmp_path / "host.db"
    database(path)
    release = Event()
    started = Event()
    closed = []

    class SlowClose(SQLiteTransactionWriter):
        def close(self):
            started.set()
            if not release.wait(3):
                raise TimeoutError("test close release")
            closed.append(get_ident())
            super().close()

    h = SQLiteWriterHost(partial(SlowClose, path, busy_timeout_ms=0))
    async with h.exclusive():
        a = h.dispatch("facts", insert(1), write_pending=True)
        await finish(h, a)
    waiter = asyncio.create_task(h.aclose())
    try:
        await wait_started(started)
        waiter.cancel()
        with pytest.raises(asyncio.CancelledError):
            await waiter
        with pytest.raises(RuntimeError):
            h.dispatch("facts", insert(2), write_pending=True)
        release.set()
        await asyncio.wait_for(h.aclose(), 3)
        assert len(closed) == 1 and closed[0] != get_ident()
    finally:
        release.set()
        await h.aclose()


async def test_close_failure_is_reported_and_does_not_accept_new_work(tmp_path):
    path = tmp_path / "host.db"
    database(path)

    class BadClose(SQLiteTransactionWriter):
        def close(self):
            super().close()
            raise OperationalError("close failed")

    h = SQLiteWriterHost(partial(BadClose, path, busy_timeout_ms=0))
    async with h.exclusive():
        a = h.dispatch("facts", insert(1), write_pending=True)
        await finish(h, a)
    with pytest.raises(OperationalError):
        await h.aclose()
    with pytest.raises(RuntimeError):
        h.dispatch("facts", insert(2), write_pending=True)
    assert h._executor._shutdown


async def test_base_exception_from_operation_is_contained_and_rolls_back(tmp_path):
    path = tmp_path / "host.db"
    database(path)
    h = host(path)

    class WorkerAbort(BaseException):
        pass

    def operation(c):
        c.execute("INSERT INTO facts VALUES (1)").close()
        raise WorkerAbort()

    try:
        async with h.exclusive():
            a = h.dispatch("facts", operation, write_pending=True)
            result, outcome = await finish(h, a)
            assert isinstance(result.error, WorkerAbort) and outcome.outcome == "uncertain"
            assert read(path) == ()
    finally:
        await h.aclose()


async def test_worker_capacity_is_one_and_shutdown_never_joins_on_coordinator(
    tmp_path, monkeypatch
):
    path = tmp_path / "host.db"
    database(path)
    h = host(path)
    # Architectural resource boundary: even a just-finished job must not cause
    # another executor thread to take ownership of the SQLite connection.
    assert h._executor._max_workers == 1
    original = h._executor.shutdown
    waits = []

    def shutdown(*, wait=True):
        waits.append(wait)
        return original(wait=False)

    monkeypatch.setattr(h._executor, "shutdown", shutdown)
    async with h.exclusive():
        a = h.dispatch("facts", insert(1), write_pending=True)
        await finish(h, a)
    await h.aclose()
    assert waits and not any(waits)


async def test_retained_work_state_is_taken_at_settlement_after_overflow(tmp_path):
    path = tmp_path / "host.db"
    database(path)
    h = host(path)
    q = queue()
    record = item(1)
    q.admit(record)
    lease = q.lease_through(record.candidate.order)
    health = PersistenceHealth(("facts",))

    def failing(c):
        raise OperationalError("write failed")

    try:
        async with h.exclusive():
            a = h.dispatch("facts", failing, write_pending=True)
            result = await h.wait(a)
            q.publish_capacity(RESERVE)
            q.admit(item(2))
            assert q.pending_orders == ()
            outcome = h.settle(a, result, retained=bool(q.pending_orders))
            assert outcome.retained is False
            q.retry(lease)
            health.record(outcome)
            assert health.write_failing  # No committed durable write since failure.
            a = h.dispatch("facts", insert(1), write_pending=True, retry_failed=True)
            result, outcome = await finish(h, a)
            health.record(outcome)
            assert not health.write_failing
    finally:
        await h.aclose()


@pytest.mark.parametrize(
    "entry,pending", [("dispatch", True), ("dispatch", False), ("close", False)]
)
async def test_failed_thread_start_cannot_leave_orphaned_write_for_later_dispatch(
    tmp_path, monkeypatch, entry, pending
):
    from threading import Thread

    path = tmp_path / "host.db"
    database(path)
    h = host(path)
    original = Thread.start

    def unavailable(self):
        raise RuntimeError("cannot start worker")

    try:
        async with h.exclusive():
            with monkeypatch.context() as scoped:
                scoped.setattr(Thread, "start", unavailable)
                if entry == "dispatch":
                    attempt = h.dispatch("facts", insert(1), write_pending=pending)
                    completion = await h.wait(attempt)
                    assert isinstance(completion.error, RuntimeError)
                    outcome = h.settle(attempt, completion, retained=True)
                    if pending:
                        assert outcome.outcome == "failed" and outcome.retained is True
                    else:
                        assert outcome is None
                else:
                    with pytest.raises(RuntimeError):
                        await h.aclose()
            assert Thread.start is original
            # ThreadPoolExecutor queues before starting its first thread. The failed
            # submission must be cancelled and this host must stop accepting work.
            with pytest.raises(RuntimeError):
                h.dispatch("facts", insert(2), write_pending=True)
            assert read(path) == () and h.active is None
            # Only the executor stop sentinel may remain, not a WorkItem retaining
            # the rejected write's payload/callback after failed worker startup.
            queued = h._executor._work_queue.get_nowait()
            h._executor._work_queue.put(queued)
            assert queued is None
    finally:
        await h.aclose()
