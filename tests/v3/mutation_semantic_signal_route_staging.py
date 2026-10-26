"""Selected exact semantic signal-route staging mutants in an isolated copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MODULE = "custom_components/heima/v3/runtime/semantic_signal_route_staging.py"
TEST = "tests/v3/runtime/test_semantic_signal_route_staging.py"
MUTATIONS = (
    ("approved_contract", "contract.signal_type != _SIGNAL_TYPE", "False"),
    ("assertion_and_kind", "contract.confidence_kind,", "'routine_affinity',"),
    ("scope", "if consumer.scope.scope not in candidate_contract.legal_scopes:", "if False:"),
    ("exact_target", "if target_key in routes:", "if False:"),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-signal-routes-") as directory:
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
                raise SystemExit("Signal route mutation target changed: " + name)
            baseline = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            if baseline.returncode:
                raise SystemExit(
                    "Signal route baseline failed:\n" + baseline.stdout + baseline.stderr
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
