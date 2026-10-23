"""Selected HA Sensor extraction mutations in an isolated source copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "interpret_unavailable_ha_state",
        '                if current not in ("unknown", "unavailable"):',
        "                if True:",
        "missing_or_unreadable_state",
    ),
    (
        "forget_attribute_presence",
        "                        if binding.attribute in attributes:",
        "                        if True:",
        "attribute_binding_distinguishes",
    ),
    (
        "forget_report_instant",
        "                        last_reported = state.last_reported",
        "                        last_reported = None",
        "state_binding_uses_current",
    ),
    (
        "forget_live_unit",
        '                        live_unit = attributes.get("unit_of_measurement")',
        "                        live_unit = None",
        "state_binding_uses_current",
    ),
    (
        "use_stale_calendar_placeholder",
        "                raw = extracted.value",
        "                raw = None",
        "calendar_uses_only_ready",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/adapters/ha/sensor_reader.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-ha-sensor-mutations-") as directory:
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
            "tests/v3/adapters/ha/test_sensor_reader.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit("HA Sensor baseline failed:\n" + baseline.stdout + baseline.stderr)
        original = (root / relative).read_text()
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("HA Sensor mutation target changed: " + name)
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
