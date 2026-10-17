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

from custom_components.heima.v3.storage.sqlite_continuity_watermark import (
    ContinuityWatermarkWrite,
    prepare_continuity_watermark_schema,
)
from custom_components.heima.v3.storage.sqlite_process_interruption import (
    OpenHardCrashInterruption,
    prepare_process_interruption_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.startup_interruption_gate import (
    StartupInterruptionGate,
)
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost
from tests.v3.storage.test_continuity_accounting import instant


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
