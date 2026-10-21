"""Selected semantic mutants for required-stream availability assessment."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = "custom_components/heima/v3/storage/source_availability.py"
TEST = "tests/v3/storage/test_source_availability.py"
MUTATIONS = (
    (
        "ignore_unavailable_predecessor",
        "request.start if not stream.predecessor.fact.how.available else None",
        "None",
        "test_unavailable_predecessor_stays_unavailable_until_first_available_transition",
    ),
    (
        "accept_missing_predecessor",
        "if stream.predecessor is None:\n            trustworthy = False",
        "if stream.predecessor is None:\n            trustworthy = True",
        "test_missing_predecessor_and_untrusted_metadata_fail_closed_independently",
    ),
    (
        "ignore_source_age_gap",
        "gaps = list(source_age_gaps)",
        "gaps = []",
        "test_source_age_gap_is_retained_even_when_facts_do_not_change",
    ),
    (
        "ignore_unavailable_transition",
        "elif active_start is None:\n                active_start = record.fact.when",
        "elif active_start is None:\n                active_start = None",
        "test_exact_endpoint_and_same_instant_recovery",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-source-availability-mutants-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / SOURCE
        original = source.read_text()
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
        environment = {
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "HYPOTHESIS_STORAGE_DIRECTORY": str(work / "hypothesis"),
        }
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True
        )
        if baseline.returncode != 0:
            raise SystemExit(
                "Source availability baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Source availability mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                [*command, "-k", expected],
                cwd=work,
                env=environment,
                capture_output=True,
                text=True,
            )
            if result.returncode != 1 or expected not in result.stdout:
                raise SystemExit(
                    "Source availability mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
