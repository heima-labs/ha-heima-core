"""Selected isolated CA4-162 Formula staging access mutants."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

TESTS = (
    "tests/v3/runtime/test_fusion_staging.py",
    "tests/v3/runtime/test_numeric_formula_binding.py",
)
MUTATIONS = (
    (
        "lost_sensor_admission",
        "custom_components/heima/v3/runtime/fusion_staging.py",
        "source_sensor.physical_evidence_admission,",
        "None,  # mutant drops staged evidence admission",
    ),
    (
        "lost_sensor_group",
        "custom_components/heima/v3/runtime/fusion_staging.py",
        "source_sensor.correlation_group,",
        "None,  # mutant drops staged evidence group",
    ),
    (
        "plan_not_fingerprinted",
        "custom_components/heima/v3/runtime/fusion_staging.py",
        "_canonical_resolved_formula_plan(formula_plan.binding),",
        '"unresolved-plan",',
    ),
    (
        "opening_orientation_not_fingerprinted",
        "custom_components/heima/v3/runtime/formula_topology_view.py",
        "opening.orientation,",
        "None,  # mutant drops orientation",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-formula-access-") as directory:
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
                "Formula access baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, module, target, replacement in MUTATIONS:
            source = work / module
            original = (root / module).read_text()
            if original.count(target) != 1:
                raise SystemExit("Formula access mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
