"""Targeted mutations of Sensor input staging and HA source-unit gating."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "accept_calendar_mapping_pair",
        Path("custom_components/heima/v3/runtime/sensor_input_staging.py"),
        "        if type(interpretation) is not CalendarInterpretation:",
        "        if False:",
        "incompatible_binding_interpretation",
    ),
    (
        "accept_missing_quantitative_contract",
        Path("custom_components/heima/v3/runtime/sensor_input_staging.py"),
        "    if quantitative != (type(unit_contract) is StagedQuantitativeUnitContract):",
        "    if False:",
        "quantitative_contract_presence",
    ),
    (
        "accept_live_unit_drift",
        Path("custom_components/heima/v3/runtime/sensor_input_staging.py"),
        "        return type(live_unit) is str and live_unit == contract.source_unit",
        "        return True",
        "ha_reader_checks_current_unit",
    ),
    (
        "skip_source_check",
        Path("custom_components/heima/v3/adapters/ha/binding_reader.py"),
        "                if not source_ok:\n                    return False",
        "                if False:\n                    return False",
        "ha_reader_checks_current_unit",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-sensor-input-mutations-") as directory:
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
            "tests/v3/runtime/test_sensor_input_staging.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode != 0:
            raise SystemExit("Mutation baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, relative, target, replacement, selected in MUTATIONS:
            original = (root / relative).read_text()
            if original.count(target) != 1:
                raise SystemExit(f"Sensor input mutation target changed: {name}")
            source = work / relative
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
            print(f"killed: {name}")
            source.write_text(original)


if __name__ == "__main__":
    main()
