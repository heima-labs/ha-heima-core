"""Selected Actuator candidate staging mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "allow_shared_ha_endpoint",
        "if actuator.actuator_id in by_id or actuator.entity_id in entities:",
        "if actuator.actuator_id in by_id:",
        "duplicate_ids_endpoints",
    ),
    (
        "accept_interior_exterior_claim",
        "if actuator.is_external is True and not (room_exterior or opening_exterior):",
        "if False:",
        "spatial_and_ha_endpoint",
    ),
    (
        "accept_unproven_changed_facets",
        '                channel.hold_scope == "changed_facets"',
        "                False",
        "channel_requires_compatible",
    ),
    (
        "recovery_ignores_weather",
        '                    "weather_exposed": exposed[actuator.actuator_id],',
        '                    "weather_exposed": False,',
        "recovery_fingerprint_changes",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/actuator_staging.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-actuator-mutations-") as directory:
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
            "tests/v3/runtime/test_actuator_staging.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit("Actuator baseline failed:\n" + baseline.stdout + baseline.stderr)
        original = (root / relative).read_text()
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Actuator mutation target changed: " + name)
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
