"""Selected casa definition staging mutants in an isolated copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MODULE = "custom_components/heima/v3/runtime/semantic_casa_definition_staging.py"
TEST = "tests/v3/runtime/test_semantic_casa_definition_staging.py"
MUTATIONS = (
    (
        "kind_version",
        "if type(version) is not int or version < 1:",
        "if False:",
    ),
    ("exact_scope", "if definition.scope != _CASA:", "if False:"),
    (
        "previous_cycle_slot",
        "if any(binding.previous_cycle for binding in definition.input_bindings):",
        "if False:",
    ),
    ("typed_input", "if actual_contract != value_contract:", "if False:"),
    ("upstream_dependency", "upstream.append(key)", "pass"),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-casa-definitions-") as directory:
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
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Casa definition mutation target changed: " + name)
            baseline = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            if baseline.returncode:
                raise SystemExit(
                    "Casa definition baseline failed:\n" + baseline.stdout + baseline.stderr
                )
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
