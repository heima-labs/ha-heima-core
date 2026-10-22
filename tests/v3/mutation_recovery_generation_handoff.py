"""Selected C1 Recovery observation-set producer mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "omit_observed_sensors",
        '        if role != "none":',
        "        if False:",
    ),
    (
        "include_never_actuators",
        '        if channel.power_recovery_policy == "never":',
        "        if False:",
    ),
    (
        "allow_mixed_actuator_semantics",
        "        if prior != identity:",
        "        if False:",
    ),
    (
        "omit_active_target_identities",
        "        active.append(\n            (\n                key,",
        "        continue\n        active.append(\n            (\n                key,",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-recovery-handoff-mutations-") as directory:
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
            "tests/v3/runtime/test_recovery_generation_handoff.py",
            "-q",
            "-x",
            "--hypothesis-seed=3145",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(work)}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True
        )
        if baseline.returncode:
            raise SystemExit(
                "Recovery handoff baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / "custom_components/heima/v3/runtime/recovery_generation_handoff.py"
        original = source.read_text()
        for name, old, new in MUTATIONS:
            if original.count(old) != 1:
                raise SystemExit("Recovery handoff mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Recovery handoff mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed")
            source.write_text(original)


if __name__ == "__main__":
    main()
