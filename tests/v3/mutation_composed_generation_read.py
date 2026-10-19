"""Targeted mutations of stored composition integrity checks."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "allow_duplicate_keys",
        '        if key in result:\n            raise ValueError("Configuration JSON contains a duplicate key")',
        "        if False:\n            raise ValueError('duplicate key')",
        "corrupt_latest_composition",
    ),
    (
        "allow_noncanonical_bytes",
        "    if canonical_json_bytes(value) != encoded:",
        "    if False:",
        "corrupt_latest_composition",
    ),
    (
        "allow_index_mismatch",
        "    ) != (row[0], row[1], row[3]):",
        "    ) != (manifest.composed_generation_id, manifest.previous_composed_generation_id, manifest.effective_at):",
        "corrupt_latest_composition",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/storage/read_composed_generation.py")
    original = (root / relative).read_text()
    with tempfile.TemporaryDirectory(prefix="heima-v3-composition-read-mutations-") as directory:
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
            "tests/v3/storage/test_read_composed_generation.py",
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
                raise SystemExit(f"Composition read mutation target changed: {name}")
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
