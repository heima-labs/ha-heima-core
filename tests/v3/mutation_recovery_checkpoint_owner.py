"""Selected dirty/retry mutations against the real SQLite owner tests."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "invert_dirty_gate",
        "        if not self.dirty:\n",
        "        if self.dirty:\n",
    ),
    (
        "forget_failed_retry",
        "        if completion.error is not None:\n            return outcome\n",
        "        if completion.error is not None:\n            self._pending = None\n            return outcome\n",
    ),
    (
        "ignore_committed_clock_floor",
        "        if self._committed_at is not None and when <= self._committed_at:\n",
        "        if False:\n",
    ),
    (
        "forget_committed_instant",
        "        self._committed_at = when\n",
        "        self._committed_at = None\n",
    ),
    (
        "ignore_changed_observation_set",
        "            or self._durable_set_unknown\n",
        "",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-checkpoint-owner-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/storage/recovery_checkpoint_owner.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/storage/test_recovery_checkpoint_owner.py",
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
                "Owner mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, old, new in MUTATIONS:
            if original.count(old) != 1:
                raise SystemExit("Owner mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Owner mutation survived: " + name + "\n" + result.stdout + result.stderr
                )
            print(name + ": killed")
        source.write_text(original)


if __name__ == "__main__":
    main()
