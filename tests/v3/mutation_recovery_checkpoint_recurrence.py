"""Selected cadence dirty, retry and overlapping-task mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "skip_dirty_write",
        "                if attempt is None:\n",
        "                if attempt is not None:\n",
    ),
    (
        "ignore_exact_retry",
        "                    if self._owner.failed_pending\n",
        "                    if False\n",
    ),
    (
        "start_overlapping_task",
        "        if self._task is None or self._task.done():\n",
        "        if True:\n",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-checkpoint-cadence-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/adapters/ha/recovery_checkpoint_recurrence.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/adapters/ha/test_recovery_checkpoint_recurrence.py",
            "-q",
            "-x",
            "--hypothesis-seed=3145",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True
        )
        if baseline.returncode != 0:
            raise SystemExit(
                "Cadence mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, old, new in MUTATIONS:
            if original.count(old) != 1:
                raise SystemExit("Cadence mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Cadence mutation survived: " + name + "\n" + result.stdout + result.stderr
                )
            print(name + ": killed")
        source.write_text(original)


if __name__ == "__main__":
    main()
