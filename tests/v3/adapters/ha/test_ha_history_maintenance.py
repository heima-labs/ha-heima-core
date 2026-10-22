"""Background A3 maintenance through the HA startup writer boundary."""

import asyncio
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.storage.history_maintenance import MaintainHistory
from tests.v3.storage.test_history_maintenance import maintain, record, writer


def seed(path, seconds):
    seeded = writer(path)
    try:
        for second in seconds:
            record(seeded, second)
    finally:
        seeded.close()


@pytest.mark.asyncio
async def test_ha_maintenance_runs_full_transaction_off_loop(tmp_path, monkeypatch):
    path = tmp_path / "ha-history.db"
    runtime = await start_ha_runtime(path)
    await asyncio.to_thread(seed, path, (5, 15, 20))
    outcomes = []
    original_settle = runtime._host.settle

    def capture_settle(attempt, completion, *, retained):
        outcome = original_settle(attempt, completion, retained=retained)
        outcomes.append(outcome)
        return outcome

    monkeypatch.setattr(runtime._host, "settle", capture_settle)
    try:
        result = await runtime.maintain_history(maintain())
        assert result.time.deleted_by_type == (("signal", 1),)
        assert result.count[0].deleted == 1
        with sqlite3.connect(path) as connection:
            assert connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone() == (1,)
        again = await runtime.maintain_history(maintain())
        assert again.time.deleted_by_type == (("signal", 0),)
        assert again.count[0].deleted == 0
        assert outcomes[0] is not None and outcomes[0].outcome == "committed"
        assert outcomes[1] is None
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_ha_maintenance_refuses_nonmatching_durable_inventory(tmp_path):
    path = tmp_path / "ha-history.db"
    runtime = await start_ha_runtime(path)
    try:
        with pytest.raises(TypeError):
            await runtime.maintain_history(object())  # type: ignore[arg-type]
        with pytest.raises(TypeError):
            await runtime.maintain_history(maintain(), retry_failed=1)  # type: ignore[arg-type]
        with pytest.raises(RuntimeError, match="history maintenance failed") as failure:
            await runtime.maintain_history(maintain())
        assert isinstance(failure.value.__cause__, ValueError)
        await asyncio.to_thread(seed, path, ())
        with pytest.raises(RuntimeError, match="history maintenance failed"):
            await runtime.maintain_history(maintain())
        recovered = await runtime.maintain_history(maintain(), retry_failed=True)
        assert recovered.time.deleted_by_type == (("signal", 0),)
    finally:
        await runtime.aclose()


@pytest.mark.asyncio
async def test_cancelled_ha_maintenance_settles_worker(tmp_path, monkeypatch):
    path = tmp_path / "ha-history.db"
    runtime = await start_ha_runtime(path)
    await asyncio.to_thread(seed, path, ())
    entered, released = Event(), Event()
    original = MaintainHistory.__call__

    def delayed(self, connection):
        entered.set()
        assert released.wait(5)
        return original(self, connection)

    monkeypatch.setattr(MaintainHistory, "__call__", delayed)
    try:
        task = asyncio.create_task(runtime.maintain_history(maintain()))
        assert await asyncio.to_thread(entered.wait, 5)
        task.cancel()
        released.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        result = await runtime.maintain_history(maintain())
        assert result.time.deleted_by_type == (("signal", 0),)
    finally:
        released.set()
        await runtime.aclose()


@pytest.mark.asyncio
@given(st.integers(min_value=0, max_value=5))
@settings(max_examples=8, deadline=None)
async def test_ha_maintenance_preserves_latest_state_for_generated_history(count):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "ha-history.db"
        runtime = await start_ha_runtime(path)
        await asyncio.to_thread(seed, path, tuple(range(5, 5 + count)))
        try:
            await runtime.maintain_history(maintain())
            with sqlite3.connect(path) as connection:
                retained = connection.execute("SELECT count(*) FROM cycle_facts_v1").fetchone()[0]
            assert retained == min(count, 1)
        finally:
            await runtime.aclose()
