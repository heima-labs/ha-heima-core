"""Selected frozen calendar Sensor view mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "failed_calendar_looks_ready",
        'if result.status == "ready" else None',
        "if True else None",
        "failed_and_ready_empty",
    ),
    (
        "refresh_changes_frozen_view",
        '        frozen[entity_id] = RawBindingInput(result.windows) if result.status == "ready" else None',
        '        frozen[entity_id] = RawBindingInput(()) if result.status == "ready" else None',
        "frozen_cycle_view",
    ),
    (
        "undeclared_calendar_is_silent",
        '            raise ValueError("Calendar entity was not declared for this cycle") from error',
        "            return None",
        "undeclared_calendar",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/adapters/ha/calendar_sensor_view.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-calendar-view-mutations-") as directory:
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
            "tests/v3/adapters/ha/test_calendar_sensor_view.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit("Calendar view baseline failed:\n" + baseline.stdout + baseline.stderr)
        original = (root / relative).read_text()
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Calendar view mutation target changed: " + name)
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
