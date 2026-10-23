"""Selected Layer-2 Sensor availability mutations in an isolated source copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "ignore_missing_binding",
        "    if not raw_available:",
        "    if False:",
        "missing_input_skips",
    ),
    (
        "accept_stale_report",
        "<= sensor.max_source_age.seconds",
        '<= float("inf")',
        "report_age_uses",
    ),
    (
        "accept_wrong_unit",
        "    if not sensor.sensor_input.check_live_source_unit(live_unit):",
        "    if False:",
        "quantitative_unit_drift",
    ),
    (
        "skip_numeric_bounds",
        "    if sensor.numeric_bounds is not None:",
        "    if False:",
        "numeric_bounds_apply",
    ),
    (
        "class_drift_blocks_value",
        '            diagnostics.append("device_class_drift")',
        '            diagnostics.append("device_class_drift")\n            return AssessedSensorReading(False, None, None, tuple(diagnostics))',
        "quantitative_unit_drift",
    ),
    (
        "retain_preparation_envelope",
        "    return AssessedSensorReading(True, fact_value, sensor.reliability, tuple(diagnostics))",
        "    return AssessedSensorReading(True, decoded.value, sensor.reliability, tuple(diagnostics))",
        "mapping_value_is_the_fact_value",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    source_path = Path("custom_components/heima/v3/runtime/sensor_assessment.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-sensor-assessment-mutations-") as directory:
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
            "tests/v3/runtime/test_sensor_assessment.py",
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
                "Sensor assessment baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        original = (root / source_path).read_text()
        source = work / source_path
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Sensor assessment mutation target changed: " + name)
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
