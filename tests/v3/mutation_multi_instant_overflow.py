"""Check same-cycle overflow instant regressions in isolated copies."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "runtime_overflow_equality",
        "custom_components/heima/v3/runtime/overflow_admission.py",
        "if entry.when < previous.when:",
        "if entry.when != previous.when:",
        "tests/v3/runtime/test_overflow_admission.py",
    ),
    (
        "global_invalidation_equality",
        "custom_components/heima/v3/runtime/queue_loss.py",
        "if when < marker.invalidated_at:",
        "if when != marker.invalidated_at:",
        "tests/v3/runtime/test_queue_loss.py",
    ),
    (
        "sqlite_invalidation_equality",
        "custom_components/heima/v3/storage/sqlite_global_queue_loss.py",
        "new_position[0] == old_position[0] and expected[3] < stored[3]",
        "new_position[0] == old_position[0] and expected[3] != stored[3]",
        "tests/v3/storage/test_sqlite_global_queue_loss.py",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-overflow-instant-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        for name, module, target, replacement, test in MUTATIONS:
            source = work / module
            original = (root / module).read_text()
            if original.count(target) != 1:
                raise SystemExit("Overflow mutation target changed: " + name)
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
                raise SystemExit("Overflow baseline failed:\n" + baseline.stdout + baseline.stderr)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
