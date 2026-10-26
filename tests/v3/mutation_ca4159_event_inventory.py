"""Selected CA4-159 composition, Actuator and dependency mutations in an isolated copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "composition_exact_key",
        "custom_components/heima/v3/runtime/producer_staging.py",
        "if key in events_by_key:",
        "if False:",
        "tests/v3/runtime/test_event_producer_staging.py",
    ),
    (
        "composition_kind",
        "custom_components/heima/v3/runtime/producer_staging.py",
        'if binding.emission_kind != "event":',
        "if False:",
        "tests/v3/runtime/test_event_producer_staging.py",
    ),
    (
        "actuator_channel_presence",
        "custom_components/heima/v3/runtime/actuator_event_declarations.py",
        "if not actuator.channels:",
        "if False:",
        "tests/v3/runtime/test_actuator_event_declarations.py",
    ),
    (
        "candidate_event_composition",
        "custom_components/heima/v3/runtime/registry_candidate.py",
        "event_declarations=actuator_event_declarations(actuators),",
        "event_declarations=(),",
        "tests/v3/runtime/test_registry_candidate.py",
    ),
    (
        "missing_event_breaking",
        "custom_components/heima/v3/runtime/event_consumer_impact.py",
        "if new is None:",
        "if False:",
        "tests/v3/runtime/test_event_consumer_impact.py",
    ),
    (
        "changed_event_owner_breaking",
        "custom_components/heima/v3/runtime/event_consumer_impact.py",
        "elif new.owner_id != old.owner_id:",
        "elif False:",
        "tests/v3/runtime/test_event_consumer_impact.py",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-ca4159-inventory-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        for name, relative, target, replacement, test in MUTATIONS:
            source = work / relative
            original = (root / relative).read_text()
            if original.count(target) != 1:
                raise SystemExit("CA4-159 mutation target changed: " + name)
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
                raise SystemExit("CA4-159 baseline failed:\n" + baseline.stdout + baseline.stderr)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
