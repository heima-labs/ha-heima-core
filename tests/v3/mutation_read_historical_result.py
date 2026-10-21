"""Selected integration mutants for the one-transaction historical owner."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = "custom_components/heima/v3/storage/read_historical_result.py"
TEST = "tests/v3/storage/test_read_historical_result.py"
MUTATIONS = (
    (
        "omit_clock_coverage",
        "clock = self.clock(connection)",
        "clock = self.process(connection)",
        "test_pending_clock_boundary_fails_closed_even_if_no_gap_row",
    ),
    (
        "ignore_stream_inventory",
        "if {item.stream_ref: item for item in reader.required_streams} != expected:",
        "if False:",
        "test_mismatched_required_inventory_is_rejected_before_sql",
    ),
    (
        "omit_retention_floors",
        "floors = self.time_floors(connection)",
        "floors = ()",
        "test_complete_event_interval_requires_all_staged_proof",
    ),
    (
        "omit_accounted_watermark",
        "continuity = self.continuity(connection)",
        "continuity = self.process(connection)",
        "test_missing_accounted_watermark_cannot_certify_history",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-read-history-mutants-") as directory:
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
            raise SystemExit("History owner baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("History owner mutation target changed: " + name)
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
                    "History owner mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
