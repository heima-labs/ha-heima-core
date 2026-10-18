"""Durable startup opening through the same worker used by the HA boundary."""

import asyncio
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha import startup
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime


@pytest.mark.asyncio
async def test_fresh_start_opens_one_durable_process_gap(tmp_path):
    path = tmp_path / "v3.sqlite3"
    owner = await start_ha_runtime(path)
    try:
        assert owner.interruption_id == 1
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT interruption_id, start_at, open_slot FROM process_interruptions_v1"
            ).fetchall() == [(1, None, 1)]
            assert connection.execute(
                "SELECT name FROM sqlite_schema WHERE name = 'continuity_watermark_v1'"
            ).fetchone() == ("continuity_watermark_v1",)
            assert connection.execute(
                "SELECT name FROM sqlite_schema WHERE name = 'composed_generations_v1'"
            ).fetchone() == ("composed_generations_v1",)
    finally:
        await owner.aclose()


@pytest.mark.asyncio
async def test_unclean_restart_reuses_one_open_gap(tmp_path):
    path = tmp_path / "v3.sqlite3"
    first = await start_ha_runtime(path)
    try:
        first_id = first.interruption_id
    finally:
        await first.aclose()
    restarted = await start_ha_runtime(path)
    try:
        assert restarted.interruption_id == first_id
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM process_interruptions_v1"
            ).fetchone() == (1,)
    finally:
        await restarted.aclose()


@pytest.mark.asyncio
@given(restarts=st.integers(min_value=1, max_value=5))
@settings(max_examples=5, deadline=None)
async def test_any_bounded_repeated_unclean_start_preserves_one_gap(restarts):
    with TemporaryDirectory(prefix="heima-v3-restart-property-") as directory:
        path = Path(directory) / "v3.sqlite3"
        for _ in range(restarts):
            owner = await start_ha_runtime(path)
            assert owner.interruption_id == 1
            await owner.aclose()
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT count(*) FROM process_interruptions_v1"
            ).fetchone() == (1,)


@pytest.mark.asyncio
async def test_unwritable_path_refuses_startup(tmp_path):
    path = tmp_path / "missing" / "v3.sqlite3"
    with pytest.raises(RuntimeError, match="schema could not be committed"):
        await start_ha_runtime(path)
    assert not path.exists()


@pytest.mark.asyncio
async def test_cancelled_bootstrap_waits_for_its_sql_and_leaves_no_open_gap(tmp_path, monkeypatch):
    entered = Event()
    release = Event()
    original = startup._prepare_startup_schema

    def held_schema(connection):
        entered.set()
        if not release.wait(5):
            raise TimeoutError("test worker was not released")
        return original(connection)

    monkeypatch.setattr(startup, "_prepare_startup_schema", held_schema)
    path = tmp_path / "v3.sqlite3"
    task = asyncio.create_task(start_ha_runtime(path))
    assert await asyncio.to_thread(entered.wait, 5)
    task.cancel()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT count(*) FROM process_interruptions_v1").fetchone() == (
            0,
        )
