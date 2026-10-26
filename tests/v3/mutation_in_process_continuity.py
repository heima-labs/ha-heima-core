"""Selected continuity snapshot mutations in an isolated checkout copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    ("bare_barrier_intake", "if type(intake) is not CompleteIntakeEvidence:", "if False:"),
    (
        "foreign_generation",
        "if intake.generation_id != self._generation_id:",
        "if False:",
    ),
    ("missing_intake", "and since is not None", "and True"),
    ("pending_process", "process_trust = False", "process_trust = True"),
    (
        "pending_stream",
        "stream_trust[boundary.scope] = False",
        "stream_trust[boundary.scope] = True",
    ),
    ("future_closure_clip", "True, active_at_barrier", "True, boundary.end is None"),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/in_process_continuity.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-continuity-mutations-") as directory:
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
            "tests/v3/runtime/test_in_process_continuity.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit("Continuity baseline failed:\n" + baseline.stdout + baseline.stderr)
        source = work / relative
        original = (root / relative).read_text()
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Continuity mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
