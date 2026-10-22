"""Selected CA4-151 intake-composition mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "recovery_cycle_owner.py",
        "ignore_power_sensor_role",
        "            has_declared_sensor=self._has_power_sensor,\n",
        "            has_declared_sensor=False,\n",
    ),
    (
        "recovery_power_evidence.py",
        "exclude_exact_half",
        "2 * affected_count >= baselined_count",
        "2 * affected_count > baselined_count",
    ),
    (
        "recovery_cycle_owner.py",
        "ignore_declared_transition",
        'inputs, power_evidence=cause == "declared_sensor" or pattern',
        "inputs, power_evidence=False or pattern",
    ),
    (
        "recovery_cycle_owner.py",
        "repeat_declared_transition",
        "        self._power_transition_pending = False\n        self._pattern_reported |= pattern",
        "        self._power_transition_pending = True\n        self._pattern_reported |= pattern",
    ),
    (
        "recovery_first_reads.py",
        "ignore_silent_baseline",
        "        self._unread_baselined_count = len(self._baselines)\n",
        "        self._unread_baselined_count = 0\n",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-recovery-cycle-mutations-") as directory:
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
            "tests/v3/runtime/test_recovery_cycle_owner.py",
            "tests/v3/runtime/test_recovery_first_reads.py",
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
                "Recovery cycle baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for filename, name, old, new in MUTATIONS:
            source = work / "custom_components/heima/v3/runtime" / filename
            original = source.read_text()
            if original.count(old) != 1:
                raise SystemExit("Recovery cycle mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Recovery cycle mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed")
            source.write_text(original)


if __name__ == "__main__":
    main()
