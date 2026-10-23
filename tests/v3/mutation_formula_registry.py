"""Selected core Formula registry and configuration mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "allow_registration_after_freeze",
        '        if self._frozen is not None:\n            raise RuntimeError("Formula registry is frozen")',
        '        if False:\n            raise RuntimeError("Formula registry is frozen")',
        "core_registry_freezes",
    ),
    (
        "skip_configuration_size_bound",
        "    if len(encoded) > 16 * 1024:",
        "    if False:",
        "configuration_is_bounded",
    ),
    (
        "return_mutable_configuration",
        "    frozen = _freeze(value, 1)",
        "    frozen = value",
        "configuration_is_bounded",
    ),
    (
        "call_compute_below_floor",
        "    if sum(fact.how.available for fact in facts) < formula.min_inputs:",
        "    if False:",
        "formula_result_modes_and_unavailable_floor",
    ),
    (
        "accept_invalid_inherited_index",
        "            if type(index) is not int or not 0 <= index < len(facts):",
        "            if False:",
        "formula_result_contract_violations_are_unavailable",
    ),
    (
        "skip_result_payload_validation",
        "        frozen = freeze_house_fact_value(value)",
        "        frozen = type('Unchecked', (), {'value': value})()",
        "formula_result_contract_violations_are_unavailable",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/formula_registry.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-formula-registry-mutations-") as directory:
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
            "tests/v3/runtime/test_formula_registry.py",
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
                "Formula registry baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        original = (root / relative).read_text()
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Formula registry mutation target changed: " + name)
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
