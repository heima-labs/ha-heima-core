"""Targeted semantic mutants for matched global close/open sequencing."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "omit_queue_cut",
        "queue.begin_global_closure(snapshot.completed, expected_loss)",
        "pass  # queue cut omitted",
        "sequence_binds_accounted_cut",
    ),
    (
        "accept_failed_close",
        "if completion.error is None:",
        "if True:",
        "sequence_retries_uncertain_close",
    ),
    (
        "allow_changed_epoch_id",
        "if self._next_epoch_id is not None and epoch_id != self._next_epoch_id:",
        "if False:",
        "sequence_binds_accounted_cut",
    ),
    (
        "skip_opening_ack",
        "self._queue.acknowledge(active[2])",
        "self._queue.retry(active[2])",
        "sequence_reopens_same_epoch",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/storage/global_closure_sequence.py")
    original = (root / relative).read_text()
    with tempfile.TemporaryDirectory(prefix="heima-global-sequence-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / relative
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/storage/test_sqlite_global_queue_closure.py",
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
                "Global-sequence baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement, expected in MUTATIONS:
            if name == "accept_failed_close":
                if original.count(target) != 2:
                    raise SystemExit("Global-sequence mutation target changed: " + name)
            elif original.count(target) != 1:
                raise SystemExit("Global-sequence mutation target changed: " + name)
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
                    "Global-sequence mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
