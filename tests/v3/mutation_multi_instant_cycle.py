"""Selected multi-instant cycle mutants in an isolated copied test tree."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

TESTS = (
    "tests/v3/runtime/test_state_acceptance.py",
    "tests/v3/runtime/test_event_cycle_ingress.py",
    "tests/v3/runtime/test_state_buffer.py",
    "tests/v3/runtime/test_event_buffer.py",
    "tests/v3/runtime/test_cycle_runner.py",
)
MUTATIONS = (
    (
        "upper_cycle_bound",
        "custom_components/heima/v3/runtime/state_acceptance.py",
        "if when > cycle.when or (",
        "if False or (",
    ),
    (
        "previous_cycle_bound",
        "custom_components/heima/v3/runtime/state_acceptance.py",
        "when <= cycle.previous_when",
        "False",
    ),
    (
        "normalized_ingress_order",
        "custom_components/heima/v3/runtime/state_acceptance.py",
        "self._last_assigned_when = assigned",
        "self._last_assigned_when = None",
    ),
    (
        "ordered_state_instants",
        "custom_components/heima/v3/runtime/state_buffer.py",
        "if when < previous.fact.when:",
        "if when != previous.fact.when:",
    ),
    (
        "ordered_event_instants",
        "custom_components/heima/v3/runtime/event_buffer.py",
        "if when < prior_when:",
        "if when != prior_when:",
    ),
    (
        "event_order_instant",
        "custom_components/heima/v3/runtime/event_cycle_ingress.py",
        "allocate_order(self._cycle, fact.when)",
        "allocate_order(self._cycle)",
    ),
    (
        "runner_clock_floor",
        "custom_components/heima/v3/runtime/cycle_runner.py",
        "previous_when=tick.previous_when",
        "previous_when=None",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-multi-instant-") as directory:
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
            *TESTS,
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit("Multi-instant baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, path, target, replacement in MUTATIONS:
            source = work / path
            original = (root / path).read_text()
            if original.count(target) != 1:
                raise SystemExit("Multi-instant mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
