"""Selected A4 cycle timing mutations in an isolated source copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "start_on_every_event",
        "        if self._start is None:\n            self._start = self._owner.begin_cycle",
        "        if True:\n            self._start = self._owner.begin_cycle",
    ),
    (
        "complete_without_sample",
        "            self._owner.complete_cycle(self._start, self._monotonic_ns(), self._process_cpu_ns())",
        "            self._owner.abort_cycle(self._start)",
    ),
    (
        "aborted_cycle_is_counted",
        "            self._owner.abort_cycle(self._start)",
        "            self._owner.complete_cycle(self._start, self._monotonic_ns(), self._process_cpu_ns())",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-cycle-timing-mutations-") as directory:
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
            "tests/v3/adapters/ha/test_cycle_resource_timing.py",
            "-q",
            "-x",
            "--hypothesis-seed=3145",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(work)}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True
        )
        if baseline.returncode:
            raise SystemExit("Cycle timing baseline failed:\n" + baseline.stdout + baseline.stderr)
        source = work / "custom_components/heima/v3/adapters/ha/cycle_resource_timing.py"
        original = source.read_text()
        for name, old, new in MUTATIONS:
            if original.count(old) != 1:
                raise SystemExit("Cycle timing mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Cycle timing mutation survived: " + name + "\n" + result.stdout + result.stderr
                )
            print(name + ": killed")
            source.write_text(original)


if __name__ == "__main__":
    main()
