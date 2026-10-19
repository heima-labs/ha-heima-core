"""Targeted semantic mutations of strict numeric and bucket interpretation."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "accept_partial_decimal",
        "        if _DECIMAL.fullmatch(raw) is None:",
        "        if _DECIMAL.search(raw) is None:",
        "invalid_raw_number",
    ),
    (
        "accept_wrong_converter_pair",
        """        if registered is None or (
            registered.source_unit,
            registered.canonical_unit,
        ) != (source_unit, canonical_unit):""",
        "        if registered is None:",
        "unit_contract_rejects",
    ),
    (
        "exclude_bucket_threshold",
        "            if bucket.upper_bound is None or value <= bucket.upper_bound:",
        "            if bucket.upper_bound is None or value < bucket.upper_bound:",
        "bucket_threshold_is_inclusive",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/numeric_interpretation.py")
    original = (root / relative).read_text()
    with tempfile.TemporaryDirectory(prefix="heima-v3-numeric-mutations-") as directory:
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
            "tests/v3/runtime/test_numeric_interpretation.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode != 0:
            raise SystemExit("Mutation baseline failed:\n" + baseline.stdout + baseline.stderr)
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit(f"Numeric mutation target changed: {name}")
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
            print(f"killed: {name}")
        source.write_text(original)


if __name__ == "__main__":
    main()
