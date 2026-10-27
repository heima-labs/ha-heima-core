"""Selected paired-observation mutants in an isolated copied source tree."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

TESTS = (
    "tests/v3/runtime/test_actuator_observation_cycle_owner.py",
    "tests/v3/storage/test_inflight_eviction_owner.py",
)
MUTATIONS = (
    (
        "missing_manual_event",
        "custom_components/heima/v3/runtime/actuator_observation_cycle_owner.py",
        'if edge.origin == "manual" and not emit_manual_control_from_observation(',
        'if edge.origin == "manual" and False and not emit_manual_control_from_observation(',
    ),
    (
        "missing_state_buffer",
        "custom_components/heima/v3/runtime/actuator_observation_cycle_owner.py",
        "self._state_buffer.append(transition)",
        "pass  # mutant drops hot history",
    ),
    (
        "single_instant_queue",
        "custom_components/heima/v3/runtime/fact_retry_queue.py",
        "if when < previous_when:",
        "if when != previous_when:",
    ),
    (
        "single_instant_batch",
        "custom_components/heima/v3/storage/sqlite_cycle_batch.py",
        "if item.fact.when > intake.when:",
        "if item.fact.when != intake.when:",
    ),
    (
        "late_second_inflight_fact",
        "custom_components/heima/v3/storage/inflight_eviction_owner.py",
        "and self._next_cycle_when > completed.input_barrier.when",
        "and self._next_cycle_when < completed.input_barrier.when",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-observation-cycle-") as directory:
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
                "Observation owner baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, module, target, replacement in MUTATIONS:
            source = work / module
            original = (root / module).read_text()
            if original.count(target) != 1:
                raise SystemExit("Observation owner mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
