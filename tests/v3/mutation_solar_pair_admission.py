"""Selected isolated core Sun cycle-admission mutants."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "ignore_location_drift",
        "if current == self._observer_fingerprint:",
        "if True:",
        "changed_location_makes_both_unavailable",
    ),
    (
        "read_twice",
        "readings = self._reader.assess_solar_pair(*self._sensors, cycle.when)",
        "self._reader.assess_solar_pair(*self._sensors, cycle.when)\n                readings = self._reader.assess_solar_pair(*self._sensors, cycle.when)",
        "reads_once",
    ),
    (
        "skip_generation_preflight",
        "producer.require_generation(cycle.generation)",
        "pass",
        "generation_swap_rejects_before_ha_read",
    ),
    (
        "forget_forward",
        "self._forward_state(transition)",
        "pass",
        "reads_once",
    ),
    (
        "ignore_candidate_observer",
        "if candidate.solar_observer_location_fingerprint != observer_fingerprint:",
        "if False:",
        "candidate_binding_rejects_snapshot",
    ),
    (
        "ignore_layer2_fingerprint",
        "or layer2.definition_fingerprint != candidate.definition_fingerprint",
        "or False",
        "candidate_binding_rejects_snapshot",
    ),
    (
        "ignore_sensor_execution",
        "!= candidate.sensors.semantic_fingerprints[sensor_id]",
        "!= candidate.sensors.semantic_fingerprints[sensor_id] and False",
        "candidate_binding_rejects_snapshot",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/adapters/ha/solar_pair_admission.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-sun-admission-") as directory:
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
            "tests/v3/adapters/ha/test_solar_pair_admission.py",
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
                "Sun admission mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / relative
        original = source.read_text()
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Sun admission mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                [*command, "-k", selected],
                cwd=work,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
