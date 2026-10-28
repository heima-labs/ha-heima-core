"""Selected isolated Layer-2 Sensor registration mutants."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "wrong_source_kind",
        '"sensor", sensor.sensor_id, None, "heima", fingerprint, None',
        '"system", sensor.sensor_id, None, "heima", fingerprint, None',
        "source_identity",
    ),
    (
        "wrong_source_id",
        '"sensor", sensor.sensor_id, None, "heima", fingerprint, None',
        '"sensor", sensor.fact_type, None, "heima", fingerprint, None',
        "zero_one_and_solar_pair",
    ),
    (
        "drop_execution_identity",
        '"sensor", sensor.sensor_id, None, "heima", fingerprint, None',
        '"sensor", sensor.sensor_id, None, "heima", None, None',
        "source_identity",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/layer2_sensor_registrations.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-sensor-registrations-") as directory:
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
            "tests/v3/runtime/test_layer2_sensor_registrations.py",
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
                "Sensor registration mutation baseline failed:\n"
                + baseline.stdout
                + baseline.stderr
            )
        source = work / relative
        original = source.read_text()
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Sensor registration mutation target changed: " + name)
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
