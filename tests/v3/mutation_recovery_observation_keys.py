"""Check that recovery member keys neither require nor omit an unapproved slash rule."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "restore_single_slash_assumption",
        '        if self.kind == "actuator_channel" and "/" not in self.member_key:\n',
        '        if self.kind == "actuator_channel" and len(self.member_key.split("/")) != 2:\n',
    ),
    (
        "omit_required_separator",
        '        if self.kind == "actuator_channel" and "/" not in self.member_key:\n',
        "        if False:\n",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-recovery-key-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/contracts/recovery_observations.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/contracts/test_recovery_observations.py",
            "-q",
            "-x",
            "--hypothesis-seed=3145",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True
        )
        if baseline.returncode != 0:
            raise SystemExit("Key mutation baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, old, new in MUTATIONS:
            if original.count(old) != 1:
                raise SystemExit("Key mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Key mutation survived: " + name + "\n" + result.stdout + result.stderr
                )
            print(name + ": killed")
        source.write_text(original)


if __name__ == "__main__":
    main()
