"""Selected isolated CA4-162 physical-evidence binding mutants."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MODULE = "custom_components/heima/v3/runtime/physical_evidence_formula.py"
TESTS = (
    "tests/v3/runtime/test_physical_evidence_formula.py",
    "tests/v3/runtime/test_fusion_staging.py",
)
MUTATIONS = (
    (
        "profile_admission_lost",
        "binding, item.physical_evidence_admission, item.correlation_group",
        'binding, "corroborating", item.correlation_group',
    ),
    (
        "profile_group_lost",
        "binding, item.physical_evidence_admission, item.correlation_group",
        'binding, item.physical_evidence_admission, "constant-group"',
    ),
    (
        "corroborating_threshold_ignored",
        "if no_true_dwell and any(",
        "if False and no_true_dwell and any(",
    ),
    (
        "binding_index_coverage_ignored",
        "if set(by_index) != set(range(len(inputs))):",
        "if False and set(by_index) != set(range(len(inputs))):",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-physical-binding-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / MODULE
        original = source.read_text()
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
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit(
                "Physical binding baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Physical binding mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
