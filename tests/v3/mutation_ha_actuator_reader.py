"""Selected isolated behavioral mutants of the staged HA Actuator reader."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MODULE = "custom_components/heima/v3/adapters/ha/actuator_reader.py"
TEST = "tests/v3/adapters/ha/test_actuator_reader.py"
MUTATIONS = (
    (
        "wrong_ha_entity",
        "self._entity_id = actuator.entity_id",
        'self._entity_id = "light.unregistered"',
    ),
    (
        "lost_availability_epoch",
        'if state.state in ("unknown", "unavailable"):',
        'if state.state in ("unknown",):',
    ),
    (
        "unbounded_facet",
        "if len(encoded) > self._bounds[key]:",
        "if False and len(encoded) > self._bounds[key]:",
    ),
    (
        "false_manual_origin",
        'VerifiedObservationOrigin("unknown", "none")',
        'VerifiedObservationOrigin("manual", "approved_physical_control")',
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-ha-actuator-") as directory:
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
            raise SystemExit("HA Actuator baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("HA Actuator mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
