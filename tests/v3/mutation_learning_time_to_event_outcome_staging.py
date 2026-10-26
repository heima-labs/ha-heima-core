"""Selected Layer-3 time-to-event staging mutations in an isolated copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "horizon_revalidation",
        "custom_components/heima/v3/runtime/learning_time_to_event_outcome_staging.py",
        "Window(outcome.horizon.seconds)",
        "outcome.horizon",
    ),
    (
        "filter_detachment",
        "custom_components/heima/v3/runtime/learning_time_to_event_outcome_staging.py",
        "freeze_house_fact_value(value).value",
        "value",
    ),
    (
        "exact_event_claim",
        "custom_components/heima/v3/runtime/learning_fact_slot.py",
        "if claim is None or claim.owner_id != owner_id:",
        "if False:",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-time-to-event-mutations-") as directory:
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
            "tests/v3/runtime/test_learning_time_to_event_outcome_staging.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit("Time-to-event baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, relative, target, replacement in MUTATIONS:
            source = work / relative
            original = (root / relative).read_text()
            if original.count(target) != 1:
                raise SystemExit("Time-to-event mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
