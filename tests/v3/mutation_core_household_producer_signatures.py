"""Selected CA4-158 core signature mutations in an isolated copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    ("guest_version", '_GUEST_VERSION = "1"', '_GUEST_VERSION = "2"'),
    (
        "omit_guest_defaults",
        'guest_inputs["guest_room_ids"] = list(staged.defaults.guest_room_ids)',
        'guest_inputs["guest_room_ids"] = []',
    ),
    (
        "include_tracked_static_presence",
        "if person_plan.initial_unavailable_claim is not None:",
        "if True:",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/core_household_producer_signatures.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-core-household-mutations-") as directory:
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
            "tests/v3/runtime/test_core_household_producer_signatures.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command,
            cwd=work,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        if baseline.returncode:
            raise SystemExit(
                "Core household baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / relative
        original = (root / relative).read_text()
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Core household mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command,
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
