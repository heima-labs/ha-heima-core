"""Targeted mutations of Layer-2 Sensor candidate validation."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "accept_unknown_room",
        "        room_ids=rooms.room_ids,",
        '        room_ids=rooms.room_ids | frozenset({"attic"}),',
        "unknown_room_and_reserved",
    ),
    (
        "accept_duplicate_sensor_id",
        "        if sensor.sensor_id in by_id:",
        "        if False:",
        "sensor_identity_is_unique",
    ),
    (
        "accept_passage_observation",
        '            if matched_opening.kind == "passage":',
        "            if False:",
        "related_opening_requires",
    ),
    (
        "accept_out_of_range_reliability",
        "        if not 0 <= self.reliability <= 1:",
        "        if False:",
        "reliability_rejects",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/sensor_staging.py")
    original = (root / relative).read_text()
    with tempfile.TemporaryDirectory(prefix="heima-v3-sensor-mutations-") as directory:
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
            "tests/v3/runtime/test_sensor_staging.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit(f"Sensor mutation target changed: {name}")
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                [*command, "-k", selected],
                cwd=work,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            if result.returncode == 0:
                raise SystemExit(f"Sensor mutant survived: {name}")
            print(f"killed: {name}")
            source.write_text(original)


if __name__ == "__main__":
    main()
