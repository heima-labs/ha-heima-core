"""ARCH storage format admission before any startup write."""

import sqlite3

import pytest

from custom_components.heima.v3.adapters.ha import startup
from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime
from custom_components.heima.v3.storage.storage_format import (
    V3_STORAGE_FORMAT,
    StorageFormatRefused,
    check_storage_format,
)


@pytest.mark.parametrize(
    ("has_table", "version", "refused"),
    (
        (False, 1, False),
        (False, 0, False),
        (True, V3_STORAGE_FORMAT, False),
        (True, 0, True),
        (True, 1, True),
    ),
)
def test_arch_s7_format_gate_mcdc(has_table, version, refused):
    with sqlite3.connect(":memory:") as connection:
        if has_table:
            connection.execute("CREATE TABLE process_interruptions_v1 (id INTEGER)")
        connection.execute(f"PRAGMA user_version = {version}")
        result = check_storage_format(connection, startup._REQUIRED_TABLES)
    assert isinstance(result, StorageFormatRefused) is refused
    if refused:
        assert result is not None
        assert (result.found, result.expected) == (version, V3_STORAGE_FORMAT)


@pytest.mark.parametrize(
    ("has_table", "version", "expected"),
    (
        (False, 0, V3_STORAGE_FORMAT),
        (False, 1, V3_STORAGE_FORMAT),
        (True, V3_STORAGE_FORMAT, V3_STORAGE_FORMAT),
        (True, 1, 1),
    ),
)
def test_arch_s7_schema_format_decision_mcdc(has_table, version, expected):
    with sqlite3.connect(":memory:") as connection:
        if has_table:
            connection.execute("CREATE TABLE continuity_watermark_v1 (id INTEGER)")
        connection.execute(f"PRAGMA user_version = {version}")
        connection.execute("BEGIN")
        result = startup._prepare_startup_schema(connection)
        assert connection.execute("PRAGMA user_version").fetchone() == (expected,)
        assert result.mutated is True
        connection.rollback()


@pytest.mark.asyncio
async def test_arch_s7_new_file_sets_format_and_partial_file_restarts(tmp_path):
    path = tmp_path / "heima_v3.sqlite3"
    runtime = await start_ha_runtime(path)
    await runtime.aclose()
    with sqlite3.connect(path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone() == (V3_STORAGE_FORMAT,)
        connection.execute("DROP TABLE source_age_gap_boundaries_v1")
    runtime = await start_ha_runtime(path)
    await runtime.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("version", (0, 1))
async def test_arch_s7_s13_refusal_keeps_rows_and_skips_schema(tmp_path, monkeypatch, version):
    path = tmp_path / "heima_v3.sqlite3"
    runtime = await start_ha_runtime(path)
    await runtime.aclose()
    with sqlite3.connect(path) as connection:
        before = connection.execute("SELECT * FROM process_interruptions_v1").fetchall()
        connection.execute(f"PRAGMA user_version = {version}")
    calls = []
    original = startup._prepare_startup_schema

    def schema(connection):
        calls.append(True)
        return original(connection)

    monkeypatch.setattr(startup, "_prepare_startup_schema", schema)
    with pytest.raises(StorageFormatRefused) as failure:
        await start_ha_runtime(path)
    assert (failure.value.found, failure.value.expected) == (version, V3_STORAGE_FORMAT)
    assert calls == []
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT * FROM process_interruptions_v1").fetchall() == before
