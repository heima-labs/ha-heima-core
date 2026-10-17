"""Targeted semantic mutants for durable startup interruption opening."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "forget_watermark",
        "sqlite_process_interruption.py",
        "start_at = None if watermark is None else watermark[0]",
        "start_at = None",
        "hard_crash_opening_uses",
    ),
    (
        "duplicate_open_on_restart",
        "sqlite_process_interruption.py",
        "if open_rows:",
        "if False:",
        "hard_crash_opening_uses",
    ),
    (
        "accept_failed_commit",
        "startup_interruption_gate.py",
        "if completion.error is None:\n            if type(completion.value) is not ProcessInterruptionOpening:",
        "if True:\n            if type(completion.value) is not ProcessInterruptionOpening:",
        "gate_waits_for_matched_commit",
    ),
    (
        "forget_durable_gate_result",
        "startup_interruption_gate.py",
        "self._opening = completion.value",
        "pass  # result forgotten",
        "gate_waits_for_matched_commit",
    ),
    (
        "close_without_receipt_match",
        "sqlite_process_interruption.py",
        "or receipt != identity",
        "or False",
        "closure_is_durable_exact_replay",
    ),
    (
        "close_before_intake_boundary",
        "sqlite_process_interruption.py",
        "opening.start_at is not None and intake.barrier.when <= opening.start_at",
        "False",
        "closure_requires_intake_after_known_opening",
    ),
    (
        "publish_uncommitted_closure",
        "startup_interruption_gate.py",
        "self._closure = completion.value",
        "pass  # closure forgotten",
        "closure_gate_waits_for_commit",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(
        prefix="heima-process-gap-mutations-"
    ) as directory:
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
            "tests/v3/storage/test_sqlite_process_interruption.py",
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
            check=False,
            cwd=work,
            env=environment,
            capture_output=True,
            text=True,
        )
        if baseline.returncode != 0:
            raise SystemExit(
                "Process-gap baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, filename, target, replacement, expected in MUTATIONS:
            relative = Path("custom_components/heima/v3/storage") / filename
            source = work / relative
            original = (root / relative).read_text()
            if original.count(target) != 1:
                raise SystemExit("Process-gap mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                [*command, "-k", expected],
                check=False,
                cwd=work,
                env=environment,
                capture_output=True,
                text=True,
            )
            if result.returncode != 1 or expected not in result.stdout:
                raise SystemExit(
                    "Process-gap mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
