"""Real process kills around clean-marker and startup SQLite boundaries."""

import os
import select
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from custom_components.heima.v3.storage.sqlite_clean_shutdown import RecordCleanCycleMarker
from custom_components.heima.v3.storage.sqlite_process_interruption import OpenStartupInterruption
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from tests.v3.storage.test_continuity_accounting import instant
from tests.v3.storage.test_sqlite_clean_shutdown import marker, prepared, records

CHILD = """
import sys
import time
from pathlib import Path
from custom_components.heima.v3.storage.sqlite_clean_shutdown import RecordCleanCycleMarker
from custom_components.heima.v3.storage.sqlite_process_interruption import OpenStartupInterruption
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from tests.v3.storage.test_sqlite_clean_shutdown import marker
from tests.v3.storage.test_continuity_accounting import instant

path, stage = Path(sys.argv[1]), sys.argv[2]
writer = SQLiteTransactionWriter(path, busy_timeout_ms=0)
if stage == 'before_commit':
    def held(connection):
        RecordCleanCycleMarker(marker(), instant(7))(connection)
        print('READY', flush=True)
        time.sleep(30)
    writer.run(held)
elif stage == 'after_commit':
    writer.run(RecordCleanCycleMarker(marker(), instant(7)))
    print('READY', flush=True)
    time.sleep(30)
elif stage == 'after_opening':
    writer.run(OpenStartupInterruption())
    print('READY', flush=True)
    time.sleep(30)
else:
    raise AssertionError(stage)
"""


def kill_at_boundary(path: Path, stage: str) -> None:
    root = Path(__file__).resolve().parents[3]
    environment = {**os.environ, "PYTHONPATH": str(root), "PYTHONDONTWRITEBYTECODE": "1"}
    process = subprocess.Popen(
        [sys.executable, "-c", CHILD, str(path), stage],
        cwd=root,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert process.stdout is not None
        ready, _, _ = select.select([process.stdout], [], [], 10)
        if not ready or process.stdout.readline() != "READY\n":
            process.kill()
            _, error = process.communicate(timeout=10)
            raise AssertionError(f"Child failed before {stage}: {error}")
        os.kill(process.pid, signal.SIGKILL)
        assert process.wait(timeout=10) == -signal.SIGKILL
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)
        if process.stdout is not None:
            process.stdout.close()
        if process.stderr is not None:
            process.stderr.close()


@pytest.mark.parametrize(
    "stage,marker_durable",
    [("before_commit", False), ("after_commit", True)],
)
def test_real_kill_respects_clean_marker_commit_boundary(tmp_path, stage, marker_durable):
    path = tmp_path / "killed.db"
    initial = prepared(path)
    initial.close()
    kill_at_boundary(path, stage)
    assert bool(records(path)) is marker_durable
    restarted = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        opened = restarted.run(OpenStartupInterruption())
        assert opened.start_at == instant(7)
        assert (opened.consumed_clean_cycle == marker()) is marker_durable
    finally:
        restarted.close()
    assert records(path) == ()


def test_real_kill_after_startup_commit_cannot_reuse_clean_marker(tmp_path):
    path = tmp_path / "opened.db"
    initial = prepared(path)
    initial.run(RecordCleanCycleMarker(marker(), instant(7)))
    initial.close()
    kill_at_boundary(path, "after_opening")
    assert records(path) == ()
    restarted = SQLiteTransactionWriter(path, busy_timeout_ms=0)
    try:
        reopened = restarted.run(OpenStartupInterruption())
        assert not reopened.opened
        assert reopened.consumed_clean_cycle is None
        assert reopened.start_at == instant(7)
    finally:
        restarted.close()
