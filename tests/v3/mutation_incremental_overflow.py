"""Incremental overflow structural and frozen-delta mutation supplements."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "delta_frozen",
        "overflow_admission.py",
        "@dataclass(frozen=True, slots=True)\nclass OverflowAdmissionDelta:",
        "@dataclass(frozen=False, slots=True)\nclass OverflowAdmissionDelta:",
        "test_indexed_delta_is_frozen_slotted_and_preserves_prepared_metadata",
    ),
    (
        "delta_slots",
        "overflow_admission.py",
        "@dataclass(frozen=True, slots=True)\nclass OverflowAdmissionDelta:",
        "@dataclass(frozen=True, slots=False)\nclass OverflowAdmissionDelta:",
        "test_indexed_delta_is_frozen_slotted_and_preserves_prepared_metadata",
    ),
    (
        "restore_full_pressure_scan",
        "fact_retry_queue.py",
        "include = item.byte_size <= self.capacity_bytes - GLOBAL_LOSS_RESERVE_BYTES",
        "self._pending.snapshot()\n        include = item.byte_size <= self.capacity_bytes - GLOBAL_LOSS_RESERVE_BYTES",
        "test_pressure_does_not_snapshot_all_pending_facts",
    ),
    (
        "serialize_each_lost_record",
        "overflow_admission.py",
        "assert entry.stream_ref is not None\n        previous = self.updates.get(entry.stream_ref)",
        "assert entry.stream_ref is not None\n        StreamQueueLoss(entry.stream_ref, entry.loss_start, entry.when).projection()\n        previous = self.updates.get(entry.stream_ref)",
        "test_bulk_loss_serialization_depends_on_changed_streams_not_discard_count",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-incremental-overflow-mutations-") as directory:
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
            "tests/v3/runtime/test_incremental_overflow.py",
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
            source = work / "custom_components/heima/v3/runtime" / filename
            original = (root / "custom_components/heima/v3/runtime" / filename).read_text()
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
