"""Selected semantic mutants of the durable clock-gap reader."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = "custom_components/heima/v3/storage/read_clock_gap_coverage.py"
TEST = "tests/v3/storage/test_read_clock_gap_coverage.py"
MUTATIONS = (
    (
        "trust_pending_boundaries",
        "trustworthy = self.pending_boundaries_acknowledged",
        "trustworthy = True",
        "test_open_clock_gap_extends_through_request_and_pending_is_unknown",
    ),
    (
        "omit_open_gap",
        "end = self.request.end if closing is None else closing.when",
        "end = opening.when if closing is None else closing.when",
        "test_open_clock_gap_extends_through_request_and_pending_is_unknown",
    ),
    (
        "include_closed_end",
        "include_end = self.request.include_end if closing is None else closing.includes_boundary",
        "include_end = True",
        "test_closed_clock_gap_boundary_and_independent_ids",
    ),
    (
        "trust_orphan_closing",
        "if opening is None:\n                trustworthy = False",
        "if opening is None:\n                trustworthy = True",
        "test_missing_opening_or_reversed_boundary_is_unknown",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-clock-reader-mutants-") as directory:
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
                "Clock read mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Clock read mutation target changed: " + name)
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
                    "Clock read mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
