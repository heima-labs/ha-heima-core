"""Targeted semantic mutations for the staged Layer-2 read inventory."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "allow_noncalendar_entity",
        'if fullmatch(r"calendar\\.[a-z0-9_]+", self.entity_id) is None:',
        "if False:",
        "calendar_binding_requires_a_calendar_entity",
    ),
    (
        "allow_duplicate_sensor",
        "if sensor.sensor_id in seen:",
        "if False:",
        "duplicate_sensor_id_rejects",
    ),
    (
        "forget_nested_binding_validation",
        "self.binding.__post_init__()",
        "pass  # nested binding was not revalidated",
        "foreign_binding_and_mutated_nested_value",
    ),
    (
        "allow_mutable_sensor_inventory",
        "if type(self.sensors) is not tuple:",
        "if False:",
        "empty_generation_is_an_explicit",
    ),
    (
        "drop_last_sensor_identity",
        "return tuple(sensor.sensor_id for sensor in self.sensors)",
        "return tuple(sensor.sensor_id for sensor in self.sensors[:-1])",
        "property_every_distinct_sensor_remains",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/read_binding_inventory.py")
    original = (root / relative).read_text()
    with tempfile.TemporaryDirectory(prefix="heima-read-binding-mutations-") as directory:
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
            "tests/v3/runtime/test_read_binding_inventory.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "HYPOTHESIS_STORAGE_DIRECTORY": str(work / "hypothesis"),
        }
        baseline = subprocess.run(
            command,
            cwd=work,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        if baseline.returncode != 0:
            raise SystemExit("Read-binding baseline failed:\n" + baseline.stdout + baseline.stderr)
        source = work / relative
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Read-binding mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                [*command, "-k", expected],
                cwd=work,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            if result.returncode != 1 or expected not in result.stdout:
                raise SystemExit(
                    "Read-binding mutation survived: " + name + "\n" + result.stdout + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
