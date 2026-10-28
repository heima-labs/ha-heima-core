"""Selected isolated contract mutants for the staged solar Formula."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    ("ignore_horizon", "elevation <= 0", "elevation < -2", "horizon_boundary"),
    ("ignore_orientation", "opening.orientation]", '"north"]', "opening_orientation_changes"),
    ("omit_diffuse", "direct * proxy + diffuse", "direct * proxy", "irradiance_adds_diffuse"),
    (
        "ignore_missing_input",
        "if any(value is None for value in values):",
        "if False:",
        "each_required_irradiance_input",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/solar_incidence_formula.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-solar-mutants-") as directory:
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
            "tests/v3/runtime/test_solar_incidence_formula.py",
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
                "Solar mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        original = (root / relative).read_text()
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Solar mutation target changed: " + name)
            (work / relative).write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                [*command, "-k", selected],
                cwd=work,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            (work / relative).write_text(original)


if __name__ == "__main__":
    main()
