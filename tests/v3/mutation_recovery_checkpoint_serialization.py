"""Selected periodic/immediate Recovery checkpoint concurrency mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "retry_confirmation_from_tick",
        "                    if self._owner.failed_pending and self._owner.confirmation_pending:",
        "                    if False:",
    ),
    (
        "skip_prior_retry_before_normal",
        "            if self._owner.failed_pending:\n                await self._settle(self._owner.retry())\n            await self._settle(self._owner.dispatch_immediate(observed_at))",
        "            await self._settle(self._owner.dispatch_immediate(observed_at))",
    ),
    (
        "normal_retries_failed_confirmation",
        '            if self._owner.failed_pending and self._owner.confirmation_pending:\n                raise RuntimeError("Confirmation checkpoint needs its owner retry")',
        '            if False:\n                raise RuntimeError("Confirmation checkpoint needs its owner retry")',
    ),
    (
        "confirmation_skips_shared_lock",
        '        async with self._write_lock:\n            if self._closing:\n                raise RuntimeError("Recovery checkpoint cadence is closing")\n            if self._owner.failed_pending and not self._owner.confirmation_pending:',
        '        if True:\n            if self._closing:\n                raise RuntimeError("Recovery checkpoint cadence is closing")\n            if self._owner.failed_pending and not self._owner.confirmation_pending:',
    ),
    (
        "close_skips_immediate_drain",
        "        async with self._write_lock:\n            pass",
        "        return",
    ),
    (
        "close_keeps_accepting_writes",
        "    async def aclose(self) -> None:\n        self._closing = True",
        "    async def aclose(self) -> None:\n        self._closing = False",
    ),
    (
        "cancel_drops_committed_occurrence",
        "                self._retain_confirmation(occurrence, dispatch)\n                raise",
        "                raise",
    ),
    (
        "normal_write_drops_committed_occurrence",
        "            self._retain_confirmation(occurrence, dispatch)\n            if completion.error is not None:",
        "            if completion.error is not None:",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-recovery-checkpoint-serial-") as directory:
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
            "tests/v3/adapters/ha/test_recovery_checkpoint_recurrence.py",
            "-q",
            "-x",
            "--hypothesis-seed=3145",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(work)}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True
        )
        if baseline.returncode:
            raise SystemExit(
                "Recovery checkpoint baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / "custom_components/heima/v3/adapters/ha/recovery_checkpoint_recurrence.py"
        original = source.read_text()
        for name, old, new in MUTATIONS:
            if original.count(old) != 1:
                raise SystemExit("Recovery checkpoint mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Recovery checkpoint mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed")
            source.write_text(original)


if __name__ == "__main__":
    main()
