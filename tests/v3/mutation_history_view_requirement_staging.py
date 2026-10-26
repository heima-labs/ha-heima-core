"""Selected Layer-0 history requirement staging mutations in an isolated copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    ("state_kind", 'if item.slice_kind != "state_timeline":', "if False:"),
    ("event_kind", 'if item.slice_kind != "event_occurrences":', "if False:"),
    ("duplicate_id", "if item.requirement_id in seen:", "if False:"),
    ("retention_limit", "if item.horizon.seconds > retained.seconds:", "if False:"),
    ("state_registration", "if len(owners) != 1:", "if False:"),
    (
        "event_registration",
        "event = producers.event_by_key.get((stream.fact_type, stream.where))",
        "event = None",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/history_view_requirement_staging.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-history-requirement-mutations-") as directory:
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
            "tests/v3/runtime/test_history_view_requirement_staging.py",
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
                "History staging baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / relative
        original = (root / relative).read_text()
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("History staging mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
