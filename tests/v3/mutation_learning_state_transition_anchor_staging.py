"""Selected Layer-3 state-transition staging mutations in an isolated copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    ("filter_tuple", "if type(values) is not tuple:", "if False:"),
    ("filter_copy", "freeze_house_fact_value(value).value", "value"),
    (
        "declaration_guard",
        "if type(anchor) is not StateTransitionAnchor:",
        "if False:",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path(
        "custom_components/heima/v3/runtime/learning_state_transition_anchor_staging.py"
    )
    with tempfile.TemporaryDirectory(prefix="heima-v3-transition-anchor-mutations-") as directory:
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
            "tests/v3/runtime/test_learning_state_transition_anchor_staging.py",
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
                "Transition-anchor baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / relative
        original = (root / relative).read_text()
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Transition-anchor mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
