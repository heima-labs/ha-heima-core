"""Semantic mutations for active-inventory intake collection."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "skip_start_health",
        "if not healthy_before:",
        "if False:",
        "unhealthy_source_prevents_evidence",
    ),
    (
        "skip_generation_fence",
        "if current_inventory() is not inventory:",
        "if False:",
        "replacement_with_same_generation_id",
    ),
    (
        "skip_end_health",
        "if not healthy_after:",
        "if False:",
        "unhealthy_source_prevents_evidence",
    ),
    (
        "skip_final_sensor",
        "for sensor in inventory.sensors:",
        "for sensor in inventory.sensors[:-1]:",
        "property_each_active_sensor_is_read_exactly_once",
    ),
    (
        "ignore_unavailable_sensor",
        "binding_id=sensor.sensor_id, available=available",
        "binding_id=sensor.sensor_id, available=True",
        "reads_every_sensor_once",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/active_intake.py")
    original = (root / relative).read_text()
    with tempfile.TemporaryDirectory(
        prefix="heima-active-intake-mutations-"
    ) as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(
                root / name, work / name, ignore=shutil.ignore_patterns("__pycache__")
            )
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/runtime/test_active_intake.py",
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
            raise SystemExit(
                "Active-intake baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / relative
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Active-intake mutation target changed: " + name)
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
                    "Active-intake mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
