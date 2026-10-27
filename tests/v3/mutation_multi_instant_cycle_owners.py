"""Check overflow owner barrier guards with isolated equality mutants."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "overflow_owner_equality",
        "custom_components/heima/v3/storage/overflow_cycle_owner.py",
        "record.when > completed.input_barrier.when",
        "record.when != completed.input_barrier.when",
        "tests/v3/storage/test_overflow_cycle_owner.py",
    ),
    (
        "inflight_owner_equality",
        "custom_components/heima/v3/storage/inflight_eviction_owner.py",
        "record.when > completed.input_barrier.when",
        "record.when != completed.input_barrier.when",
        "tests/v3/storage/test_inflight_eviction_owner.py",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-cycle-owner-instant-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        for name, module, target, replacement, test in MUTATIONS:
            source = work / module
            original = (root / module).read_text()
            if original.count(target) != 1:
                raise SystemExit("Cycle-owner mutation target changed: " + name)
            command = [
                sys.executable,
                "-m",
                "pytest",
                "-p",
                "no:cacheprovider",
                "-c",
                "pytest-v3.ini",
                test,
                "--hypothesis-seed=3145",
                "-x",
                "-q",
            ]
            baseline = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            if baseline.returncode:
                raise SystemExit(
                    "Cycle-owner baseline failed:\n" + baseline.stdout + baseline.stderr
                )
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
