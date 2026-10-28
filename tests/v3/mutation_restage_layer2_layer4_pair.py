"""Check that the pair restager uses current core and signal contracts."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MODULE = "custom_components/heima/v3/storage/restage_layer2_layer4_pair.py"
TEST = "tests/v3/storage/test_restage_layer2_layer4_pair.py"
MUTATIONS = (
    (
        "ignore_core_upgrade",
        "core_versions=core_versions,",
        'core_versions={**core_versions, "room_occupancy": 1},',
    ),
    (
        "ignore_signal_upgrade",
        "indirect_contracts=indirect_contracts,",
        "indirect_contracts=(),",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-pair-restage-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / MODULE
        original = (root / MODULE).read_text()
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            TEST,
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit("Pair restage baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Pair restage mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
