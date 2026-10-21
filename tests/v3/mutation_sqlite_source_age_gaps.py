"""Selected semantic mutants for durable source-age gap boundaries."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = "custom_components/heima/v3/storage/sqlite_source_age_gaps.py"
TEST = "tests/v3/storage/test_sqlite_source_age_gaps.py"
MUTATIONS = (
    (
        "accept_conflicting_replay",
        "if stored != expected:",
        "if False:",
        "test_replay_is_exact_and_conflict_fails_closed",
    ),
    (
        "accept_orphan_closing",
        "if opening is None or (closing is not None and closing < opening):",
        "if False:",
        "test_orphan_reversed_pending_and_missing_binding_are_unknown",
    ),
    (
        "include_recovery_boundary",
        "self.request.include_end if closing is None else False,",
        "self.request.include_end if closing is None else True,",
        "test_property_closed_gap_end_is_exclusive",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-source-gap-mutants-") as directory:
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
            raise SystemExit("Source gap baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Source gap mutation target changed: " + name)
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
                    "Source gap mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
