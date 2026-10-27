"""Selected CA4-160 staging mutants in an isolated copied test tree."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MODULE = "custom_components/heima/v3/runtime/cooking_heat_source_staging.py"
TESTS = (
    "tests/v3/runtime/test_sensor_staging.py",
    "tests/v3/runtime/test_fusion_staging.py",
)
MUTATIONS = (
    (
        "stable_producer_suffix",
        "if fact_type == _BASE or fact_type != _PREFIX + producer_id:",
        "if False:",
    ),
    ("room_scope", 'if where.scope != "room":', "if False:"),
    ("boolean_contract", "if value_contract != _BOOLEAN:", "if False:"),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-cooking-heat-") as directory:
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
            *TESTS,
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit("Cooking heat baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Cooking heat mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
