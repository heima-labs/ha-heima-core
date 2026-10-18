"""Targeted semantic mutations for HA binding extraction."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "trust_unavailable_state",
        'if state.state in ("unknown", "unavailable"):',
        "if False:",
        "missing_or_unreadable_path",
    ),
    (
        "trust_missing_attribute",
        "if binding.attribute not in state.attributes:",
        "if False:",
        "missing_or_unreadable_path",
    ),
    (
        "read_state_instead_of_attribute",
        "RawBindingInput(state.attributes[binding.attribute])",
        "RawBindingInput(state.state)",
        "state_and_attribute_read_their_declared_raw_paths",
    ),
    (
        "assume_calendar_extraction_exists",
        "if calendar is None:",
        "if False:",
        "calendar_requires_ready_active_now_extraction",
    ),
    (
        "treat_failed_calendar_as_empty",
        "if raw is None:",
        "if False:",
        "calendar_requires_ready_active_now_extraction",
    ),
    (
        "ignore_interpretation_availability",
        "return available",
        "return True",
        "interpretation_failure_or_invalid_result",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/adapters/ha/binding_reader.py")
    original = (root / relative).read_text()
    with tempfile.TemporaryDirectory(prefix="heima-ha-binding-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(
                root / name, work / name, ignore=shutil.ignore_patterns("__pycache__")
            )
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/adapters/ha/test_binding_reader.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "HYPOTHESIS_STORAGE_DIRECTORY": str(work / "hypothesis"),
        }
        baseline = subprocess.run(
            command,
            cwd=work,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        if baseline.returncode != 0:
            raise SystemExit(
                "HA binding baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / relative
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("HA binding mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                [*command, "-k", expected],
                cwd=work,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            if result.returncode != 1 or expected not in result.stdout:
                raise SystemExit(
                    "HA binding mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
