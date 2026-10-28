"""Selected isolated Layer-2 Actuator channel registration mutants."""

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
        '"system",\n                        actuator.actuator_id,',
        '"analyzer",\n                        actuator.actuator_id,',
        "fixed_source",
    ),
    (
        "wrong_source_id",
        'actuator.actuator_id,\n                        "channel_observation"',
        'actuator.entity_id,\n                        "channel_observation"',
        "fixed_source",
    ),
    (
        "drop_execution_fingerprint",
        '"heima",\n                        fingerprint,',
        '"heima",\n                        None,',
        "fixed_source",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/layer2_actuator_registrations.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-actuator-registrations-") as directory:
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
            "tests/v3/runtime/test_layer2_actuator_registrations.py",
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
                "Actuator registration mutation baseline failed:\n"
                + baseline.stdout
                + baseline.stderr
            )
        source = work / relative
        original = source.read_text()
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Actuator registration mutation target changed: " + name)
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
