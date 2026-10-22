"""Selected clock-gap owner mutants across accounting and SQLite settlement."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

SOURCE = Path("custom_components/heima/v3/storage/clock_gap_owner.py")
TEST = "tests/v3/storage/test_clock_gap_owner.py"
MUTATIONS = (
    (
        "omit_opening_obligation",
        'self._queue(ClockGapBoundaryWrite(gap_id, "opening", gap.start, True))',
        "pass  # mutant omits opening obligation",
        "test_forward_gap_needs_both_boundaries_and_matched_receipts",
    ),
    (
        "forget_periodic_end",
        "self._gaps[gap_id] = replace(state, gap=finished)",
        "pass  # mutant forgets resolved end",
        "test_periodic_check_ends_on_next_cycle_and_independent_ids",
    ),
    (
        "ack_failed_sql",
        "if completion.error is not None:\n            return outcome",
        "if False:\n            return outcome",
        "test_failed_boundary_keeps_accounting_pending_until_explicit_retry",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-clock-gap-owner-mutants-") as directory:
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
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit(
                "Clock gap owner baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit(f"Clock gap owner mutation target changed: {name}")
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
