"""Selected registry bootstrap mutants in an isolated copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    ("omit_solar", "    register_solar_incidence_formula(registry)", "    pass  # mutant"),
    ("omit_physical", "    register_physical_evidence_formula(registry)", "    pass  # mutant"),
    ("leave_open", "    registry.freeze()", "    pass  # mutant"),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/core_formula_bootstrap.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-core-formulas-") as directory:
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
            "tests/v3/runtime/test_core_formula_bootstrap.py",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit(
                "Bootstrap mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / relative
        original = source.read_text()
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Bootstrap mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
