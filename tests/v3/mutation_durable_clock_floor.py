"""Target clock-floor source selection and invalid-boundary handling."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "cycle_marker_omitted",
        '    "SELECT MAX(completed_at) FROM cycle_commit_markers_v1",\n',
        "",
    ),
    (
        "clock_gap_omitted",
        '    "SELECT MAX(when_utc) FROM clock_gap_boundaries_v1",\n',
        "",
    ),
    (
        "latest_reversed",
        "if latest is None or row[0] > latest:",
        "if latest is None or row[0] < latest:",
    ),
    (
        "validation_removed",
        "        parse_instant(row[0])\n",
        "",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-durable-floor-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/storage/read_durable_clock_floor.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/storage/test_read_durable_clock_floor.py",
            "tests/v3/adapters/ha/test_startup.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True
        )
        if baseline.returncode != 0:
            raise SystemExit("Durable floor baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, old, new in MUTATIONS:
            if original.count(old) != 1:
                raise SystemExit("Durable floor mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Durable floor mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed")
        source.write_text(original)


if __name__ == "__main__":
    main()
