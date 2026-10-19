"""Selected A2 queue/SQLite composition mutants."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "accept_equal_copy",
        "actual is not expected",
        "False",
        "original_leased_reference",
    ),
    (
        "omit_global_invalidation",
        "changed = GlobalEpochWrite(self.epoch_id, marker)(connection) or changed",
        "changed = changed",
        "global_opening_and_fresh_baseline",
    ),
    (
        "omit_stream_loss",
        "changed = StreamLossWrite(self.attempt.stream_losses)(connection) or changed",
        "changed = changed",
        "late_overflow_survives",
    ),
    (
        "omit_baseline_seed",
        "changed = seed(connection) or changed",
        "changed = changed",
        "global_opening_and_fresh_baseline",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/storage/sqlite_queue_attempt_batch.py")
    original = (root / relative).read_text()
    with tempfile.TemporaryDirectory(prefix="heima-v3-a2-queue-mutants-") as directory:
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
            "tests/v3/storage/test_sqlite_queue_attempt_batch.py",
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
                raise SystemExit(f"Queue batch mutation target changed: {name}")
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
