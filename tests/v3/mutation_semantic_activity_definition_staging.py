"""Selected activity definition staging mutants in an isolated copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MODULE = "custom_components/heima/v3/runtime/semantic_activity_definition_staging.py"
TEST = "tests/v3/runtime/test_semantic_activity_definition_staging.py"
MUTATIONS = (
    (
        "version",
        "if type(version) is not int or version < 1:",
        "if False:",
    ),
    ("scope", 'if where.scope != "room":', "if False:"),
    (
        "previous_cycle_slot",
        "if any(binding.previous_cycle for binding in definition.input_bindings):",
        "if False:",
    ),
    ("input_contract", "if actual != expected:", "if False:"),
    ("signal_consumer", "if profile in _SIGNAL_PROFILES:", "if False:"),
    ("ca4160_family", "not fact_type.startswith(_COOKING_PREFIX)", "False"),
    (
        "ca4160_duplicate",
        "if fact_type in seen_anchors or binding.slot_id in seen_slots:",
        "if False:",
    ),
    ("ca4160_boolean", "if actual != _BOOL:", "if False:"),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-activity-staging-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        original = (root / MODULE).read_text()
        source = work / MODULE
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
            raise SystemExit("Activity baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Activity mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
