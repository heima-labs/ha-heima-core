"""Selected behavioral mutants of canonical Actuator cycle ingress."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MODULE = "custom_components/heima/v3/runtime/actuator_observation_cycle_ingress.py"
TEST = "tests/v3/runtime/test_actuator_observation_cycle_owner.py"
MUTATIONS = (
    (
        "duplicate_becomes_initial",
        "if not self._normalizer.has_baseline(",
        "if self._normalizer.has_baseline(",
    ),
    (
        "edge_not_floored",
        "return self._owner.changed(replace(edge, when=assigned), user_actor=user_actor)",
        "return self._owner.changed(edge, user_actor=user_actor)",
    ),
    (
        "gap_does_not_reset_epoch",
        "self._normalizer.mark_unavailable(actuator_id, controlled_channel)",
        "pass  # mutant retains stale observation epoch",
    ),
    (
        "failure_block_ignored",
        "if self._blocked:",
        "if False and self._blocked:",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-actuator-ingress-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / MODULE
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            TEST,
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit(
                "Actuator ingress baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Actuator ingress mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
