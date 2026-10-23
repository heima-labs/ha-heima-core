"""Selected calendar timeline mutations against the Layer-0 contract tests."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "lose_local_midnight_dst",
        "        last = datetime.combine(end, time.min, tzinfo=local_zone)",
        "        last = datetime.combine(end, time.min, tzinfo=start.tzinfo if isinstance(start, datetime) else ZoneInfo('UTC'))",
        "timed_and_all_day_events",
    ),
    (
        "accept_invalid_interval",
        "        if bounds[1] <= bounds[0]:",
        "        if False:",
        "invalid_event_is_discarded",
    ),
    (
        "failed_refresh_reuses_old_windows",
        '        self._snapshots[entity_id] = CalendarWindowRead("failed", (), previous.refreshed_at)',
        '        self._snapshots[entity_id] = CalendarWindowRead("ready", previous.windows, previous.refreshed_at)',
        "ready_empty_failed",
    ),
    (
        "active_includes_end",
        "if item.start <= now < item.end",
        "if item.start <= now <= item.end",
        "active_half_open",
    ),
    (
        "future_excludes_horizon_end",
        "if now < item.start <= end",
        "if now < item.start < end",
        "active_half_open",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/calendar_timeline.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-calendar-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/runtime/test_calendar_timeline.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit("Calendar baseline failed:\n" + baseline.stdout + baseline.stderr)
        original = (root / relative).read_text()
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Calendar mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                [*command, "-k", selected],
                cwd=work,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
