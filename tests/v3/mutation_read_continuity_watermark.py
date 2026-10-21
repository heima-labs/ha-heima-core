"""Selected mutants for the durable continuity watermark read fence."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = "custom_components/heima/v3/storage/read_continuity_watermark.py"
TEST = "tests/v3/storage/test_read_continuity_watermark.py"
MUTATIONS = (
    (
        "exclude_exact_watermark_end",
        "observed_at >= self.request.end",
        "observed_at > self.request.end",
        "test_missing_lagging_and_pending_watermark_are_unknown",
    ),
    (
        "ignore_pending_accounting",
        "self.pending_accounting_acknowledged\n            and observed_at",
        "True\n            and observed_at",
        "test_missing_lagging_and_pending_watermark_are_unknown",
    ),
    (
        "treat_missing_watermark_as_complete",
        'return ObservationCoverage(\n            "incomplete", ("continuity_metadata_unknown",), self.request.start\n        )',
        'return ObservationCoverage("complete", (), None)',
        "test_missing_lagging_and_pending_watermark_are_unknown",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-watermark-read-mutants-") as directory:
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
                "Watermark reader baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Watermark reader mutation target changed: " + name)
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
                    "Watermark reader mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
