"""Selected post-read barrier mutations in an isolated checkout copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "capture_before_reads",
        "    for sensor in inventory.sensors:\n",
        "    capture_barrier()\n    for sensor in inventory.sensors:\n",
    ),
    (
        "skip_post_capture_fence",
        'raise RuntimeError("Active read inventory changed during barrier capture")',
        "pass",
    ),
    ("ignore_late_health", "if not healthy_after:", "if False:"),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/active_intake.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-intake-barrier-mutations-") as directory:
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
            "tests/v3/runtime/test_active_intake.py",
            "tests/v3/adapters/ha/test_binding_reader.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit("Intake baseline failed:\n" + baseline.stdout + baseline.stderr)
        source = work / relative
        original = (root / relative).read_text()
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Intake mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
