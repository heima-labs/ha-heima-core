"""Writer host immutable handles, cancellation and settlement mutation supplements."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "TransactionResult_frozen",
        "writer_host.py",
        "@dataclass(frozen=True, slots=True)\nclass TransactionResult[T]:",
        "@dataclass(frozen=False, slots=True)\nclass TransactionResult[T]:",
        "test_factory_only_handles_and_immutable_transaction_result",
    ),
    (
        "TransactionResult_slots",
        "writer_host.py",
        "@dataclass(frozen=True, slots=True)\nclass TransactionResult[T]:",
        "@dataclass(frozen=True, slots=False)\nclass TransactionResult[T]:",
        "test_factory_only_handles_and_immutable_transaction_result",
    ),
    (
        "WriterAttempt_frozen",
        "writer_host.py",
        "@dataclass(frozen=True, slots=True, init=False)\nclass WriterAttempt[T]:",
        "@dataclass(frozen=False, slots=True, init=False)\nclass WriterAttempt[T]:",
        "test_handles_are_frozen_slotted_close_is_idempotent_and_blocks_dispatch",
    ),
    (
        "WriterAttempt_slots",
        "writer_host.py",
        "@dataclass(frozen=True, slots=True, init=False)\nclass WriterAttempt[T]:",
        "@dataclass(frozen=True, slots=False, init=False)\nclass WriterAttempt[T]:",
        "test_handles_are_frozen_slotted_close_is_idempotent_and_blocks_dispatch",
    ),
    (
        "WriterCompletion_frozen",
        "writer_host.py",
        "@dataclass(frozen=True, slots=True, init=False)\nclass WriterCompletion[T]:",
        "@dataclass(frozen=False, slots=True, init=False)\nclass WriterCompletion[T]:",
        "test_handles_are_frozen_slotted_close_is_idempotent_and_blocks_dispatch",
    ),
    (
        "WriterCompletion_slots",
        "writer_host.py",
        "@dataclass(frozen=True, slots=True, init=False)\nclass WriterCompletion[T]:",
        "@dataclass(frozen=True, slots=False, init=False)\nclass WriterCompletion[T]:",
        "test_handles_are_frozen_slotted_close_is_idempotent_and_blocks_dispatch",
    ),
    (
        "cancel_transaction_with_waiter",
        "writer_host.py",
        "return await asyncio.shield(attempt._future)",
        "return await attempt._future",
        "test_cancelled_waiter_does_not_cancel_worker_or_lose_attempt",
    ),
    (
        "cancel_worker_close_with_waiter",
        "writer_host.py",
        "await asyncio.shield(self._close_future)",
        "await self._close_future",
        "test_cancelled_close_waiter_can_rejoin_same_worker_close",
    ),
    (
        "accept_copied_completion",
        "writer_host.py",
        "if attempt._future.result() is not completion:",
        "if False:",
        "test_foreign_duplicate_early_and_fabricated_completions_reject",
    ),
    (
        "validate_result_after_commit",
        "writer_host.py",
        "result = self._writer.run(checked)",
        "result = self._writer.run(operation)",
        "test_malformed_operation_result_rolls_back_before_commit",
    ),
    (
        "retain_orphan_after_start_failure",
        "writer_host.py",
        "self._executor.shutdown(wait=False, cancel_futures=True)",
        "self._executor.shutdown(wait=False, cancel_futures=False)",
        "test_failed_thread_start_cannot_leave_orphaned_write_for_later_dispatch",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-writer-host-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/runtime/pending_facts.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/storage/test_writer_host.py",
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
                "Pending-fact mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, filename, target, replacement, expected in MUTATIONS:
            source = work / "custom_components/heima/v3/storage" / filename
            original = (root / "custom_components/heima/v3/storage" / filename).read_text()
            if original.count(target) != 1:
                raise SystemExit("Pending-fact mutation target changed: " + name)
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
                    "Pending-fact mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)
        source.write_text(original)


if __name__ == "__main__":
    main()
