"""Selected isolated mutants for conditional core Sun staging."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "omit_solar_activation",
        'rule.strategy.formula_id == "environment.solar_incidence.v1"',
        'rule.strategy.formula_id == "environment.no_solar.v1"',
        "installs_exact_pair",
    ),
    (
        "omit_observer_identity",
        "snapshot.solar_observer_location_fingerprint if solar_required else None",
        '"a" * 64 if solar_required else None',
        "observer_location_changes",
    ),
    (
        "always_activate_solar",
        "if solar_required:\n        if type(core_unit_registry)",
        "if True:\n        if type(core_unit_registry)",
        "no_solar_rule",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/registry_candidate.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-solar-candidate-") as directory:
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
            "tests/v3/runtime/test_registry_solar_candidate.py",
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
                "Solar candidate mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / relative
        original = source.read_text()
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Solar candidate mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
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
            source.write_text(original)


if __name__ == "__main__":
    main()
