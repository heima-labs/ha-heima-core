"""Check that each sample source role survives extraction."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MODULE = "custom_components/heima/v3/runtime/learning_sample_source_uses.py"
TEST = "tests/v3/runtime/test_learning_sample_source_uses.py"
MUTATIONS = (
    (
        "lose_anchor",
        "if isinstance(shape.anchor, (StagedStateTransitionAnchor, StagedEventOccurrenceAnchor)):",
        "if False:",
    ),
    ("lose_features", "for feature in shape.features:", "for feature in ():"),
    ("lose_outcome", "if not isinstance(shape.outcome, NoOutcome):", "if False:"),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-sample-uses-") as directory:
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
            raise SystemExit("Sample use baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Sample use mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
