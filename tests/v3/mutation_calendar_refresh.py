"""Selected calendar refresh planning and live-owner mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "ignore_known_boundary",
        "runtime/calendar_refresh_plan.py",
        "            if boundary > now:",
        "            if False:",
        "zero_horizon_sensor_prefetches",
    ),
    (
        "failed_snapshot_skips_retry",
        "runtime/calendar_refresh_plan.py",
        '    if snapshot.status == "failed":',
        "    if False:",
        "failed_snapshot_retries",
    ),
    (
        "owner_skips_change_refresh",
        "adapters/ha/calendar_refresh_owner.py",
        "        task = asyncio.create_task(self.refresh(entity_id))",
        "        return",
        "startup_fetches_before_subscription",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    base = Path("custom_components/heima/v3")
    with tempfile.TemporaryDirectory(prefix="heima-v3-calendar-refresh-mutations-") as directory:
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
            "tests/v3/runtime/test_calendar_refresh_plan.py",
            "tests/v3/adapters/ha/test_calendar_refresh_owner.py",
            "tests/v3/adapters/ha/test_calendar_ha_lifecycle.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit(
                "Calendar refresh baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, suffix, target, replacement, selected in MUTATIONS:
            relative = base / suffix
            original = (root / relative).read_text()
            source = work / relative
            if original.count(target) != 1:
                raise SystemExit("Calendar refresh mutation target changed: " + name)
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
