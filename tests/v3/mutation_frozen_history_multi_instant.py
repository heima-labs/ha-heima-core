"""Selected same-cycle history mutants in an isolated copied test tree."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

TESTS = (
    "tests/v3/runtime/test_frozen_history_capture.py",
    "tests/v3/runtime/test_frozen_history_view.py",
)
MUTATIONS = (
    (
        "capture_requires_barrier_instant",
        "custom_components/heima/v3/runtime/frozen_history_capture.py",
        "if order.cycle_id == barrier.cycle_id and order.ordinal > barrier.max_append_ordinal:",
        "if order.cycle_id == barrier.cycle_id and (record.fact.when != barrier.when or order.ordinal > barrier.max_append_ordinal):",
    ),
    (
        "view_requires_barrier_instant",
        "custom_components/heima/v3/runtime/frozen_history_view.py",
        "if order.ordinal > barrier.max_append_ordinal:",
        "if fact.when != barrier.when or order.ordinal > barrier.max_append_ordinal:",
    ),
    (
        "capture_allows_future_instant",
        "custom_components/heima/v3/runtime/frozen_history_capture.py",
        "if record.fact.when > barrier.when or order.cycle_id > barrier.cycle_id:",
        "if order.cycle_id > barrier.cycle_id:",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-frozen-history-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            *TESTS,
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit(
                "Frozen-history baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, module, target, replacement in MUTATIONS:
            source = work / module
            original = (root / module).read_text()
            if original.count(target) != 1:
                raise SystemExit("Frozen-history mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
