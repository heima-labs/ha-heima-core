"""Selected B1 Sensor admission mutations in an isolated source copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "accept_wrong_sensor_source",
        "            or registration.source.source_id != sensor.sensor_id",
        "            or False",
        "wrong_sensor_source_rejects",
    ),
    (
        "read_before_generation_guard",
        "            self._producer.require_generation(cycle.generation)",
        "            pass  # mutant omits the early generation guard",
        "generation_swap_rejects",
    ),
    (
        "drop_diagnostics",
        "                self._report_diagnostics(reading.diagnostics)",
        "                pass  # mutant drops source-shape diagnostics",
        "source_shape_diagnostic",
    ),
    (
        "accept_unavailable_as_available",
        "                available=reading.available,",
        "                available=True,",
        "unavailable_read_creates",
    ),
    (
        "skip_inline_forward",
        "                self._forward_state(transition)",
        "                pass  # mutant omits the accepted transition",
        "read_builds_pinned_fact",
    ),
    (
        "retry_after_failed_forward",
        "            self._blocked = True",
        "            self._blocked = False",
        "failed_forwarding_blocks",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/adapters/ha/sensor_admission.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-ha-sensor-admission-mutations-") as directory:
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
            "tests/v3/adapters/ha/test_sensor_admission.py",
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
                "HA Sensor admission baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        original = (root / relative).read_text()
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("HA Sensor admission mutation target changed: " + name)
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
