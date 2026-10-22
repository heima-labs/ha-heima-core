"""Selected CA4-151 threshold and settling mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "degrade_half_threshold",
        "max(2, (inputs.member_count + 1) // 2)",
        "max(2, (inputs.member_count + 2) // 2)",
    ),
    (
        "short_settling",
        "_SETTLING_LIMIT = timedelta(seconds=120)",
        "_SETTLING_LIMIT = timedelta(seconds=119)",
    ),
    (
        "ignore_availability_transition",
        "    if transition is not None and transition > since:\n",
        "    if False and transition is not None and transition > since:\n",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-recovery-availability-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/runtime/recovery_availability.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/runtime/test_recovery_availability.py",
            "-q",
            "-x",
            "--hypothesis-seed=3145",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True
        )
        if baseline.returncode != 0:
            raise SystemExit(
                "Recovery mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, old, new in MUTATIONS:
            if original.count(old) != 1:
                raise SystemExit("Recovery mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Recovery mutation survived: " + name + "\n" + result.stdout + result.stderr
                )
            print(name + ": killed")
        source.write_text(original)


if __name__ == "__main__":
    main()
