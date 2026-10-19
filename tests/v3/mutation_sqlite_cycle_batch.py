"""Cycle facts/marker atomicity, exact replay and immutable values supplements."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "probe_ignores_fact_payload",
        "storage/sqlite_cycle_batch.py",
        "stored_facts == expected",
        "True",
        "read_only_cycle_probe_distinguishes",
    ),
    (
        "probe_treats_orphan_as_absent",
        "storage/sqlite_cycle_batch.py",
        "if stored_marker is None and not stored_facts:",
        "if stored_marker is None:",
        "cycle_probe_rejects_orphan_fact",
    ),
    (
        "CycleCommitMarker_frozen",
        "contracts/cycle_commit.py",
        "@dataclass(frozen=True, slots=True)\nclass CycleCommitMarker:",
        "@dataclass(frozen=False, slots=True)\nclass CycleCommitMarker:",
        "test_marker_result_and_operation_are_frozen_slotted_and_projection_is_bounded",
    ),
    (
        "CycleCommitMarker_slots",
        "contracts/cycle_commit.py",
        "@dataclass(frozen=True, slots=True)\nclass CycleCommitMarker:",
        "@dataclass(frozen=True, slots=False)\nclass CycleCommitMarker:",
        "test_marker_result_and_operation_are_frozen_slotted_and_projection_is_bounded",
    ),
    (
        "CycleBatchResult_frozen",
        "storage/sqlite_cycle_batch.py",
        "@dataclass(frozen=True, slots=True)\nclass CycleBatchResult:",
        "@dataclass(frozen=False, slots=True)\nclass CycleBatchResult:",
        "test_marker_result_and_operation_are_frozen_slotted_and_projection_is_bounded",
    ),
    (
        "CycleBatchResult_slots",
        "storage/sqlite_cycle_batch.py",
        "@dataclass(frozen=True, slots=True)\nclass CycleBatchResult:",
        "@dataclass(frozen=True, slots=False)\nclass CycleBatchResult:",
        "test_marker_result_and_operation_are_frozen_slotted_and_projection_is_bounded",
    ),
    (
        "CycleFactBatchWrite_frozen",
        "storage/sqlite_cycle_batch.py",
        "@dataclass(frozen=True, slots=True)\nclass CycleFactBatchWrite:",
        "@dataclass(frozen=False, slots=True)\nclass CycleFactBatchWrite:",
        "test_marker_result_and_operation_are_frozen_slotted_and_projection_is_bounded",
    ),
    (
        "CycleFactBatchWrite_slots",
        "storage/sqlite_cycle_batch.py",
        "@dataclass(frozen=True, slots=True)\nclass CycleFactBatchWrite:",
        "@dataclass(frozen=True, slots=False)\nclass CycleFactBatchWrite:",
        "test_marker_result_and_operation_are_frozen_slotted_and_projection_is_bounded",
    ),
    (
        "omit_fact_insert",
        "storage/sqlite_cycle_batch.py",
        '        connection.executemany(\n            """INSERT INTO cycle_facts_v1\n               (run_id, cycle_id, ordinal, kind, fact_bytes) VALUES (?, ?, ?, ?, ?)""",\n            (\n                (self.run_id, self.marker.cycle_id, ordinal, kind, encoded)\n                for ordinal, kind, encoded in expected\n            ),\n        ).close()\n',
        "        pass\n",
        "test_preserves_complete_inline_facts_repeated_events_and_all_transitions",
    ),
    (
        "omit_marker_insert",
        "storage/sqlite_cycle_batch.py",
        '        connection.execute(\n            """INSERT INTO cycle_commit_markers_v1 (run_id, cycle_id, completed_at)\n               VALUES (?, ?, ?)""",\n            (self.run_id, self.marker.cycle_id, self.marker.completed_at),\n        ).close()\n',
        "        pass\n",
        "test_new_cycle_and_exact_retry_have_explicit_mutation_status",
    ),
    (
        "replay_claims_new_write",
        "storage/sqlite_cycle_batch.py",
        "return CycleBatchResult(self.run_id, self.marker, False)",
        "return CycleBatchResult(self.run_id, self.marker, True)",
        "test_new_cycle_and_exact_retry_have_explicit_mutation_status",
    ),
    (
        "ignore_replay_facts",
        "storage/sqlite_cycle_batch.py",
        "if stored_facts != expected:",
        "if False:",
        "test_reusing_cycle_identity_with_different_payload_rolls_back",
    ),
    (
        "empty_batch_skips_marker",
        "storage/sqlite_cycle_batch.py",
        'if stored_facts:\n            raise ValueError("Unmarked cycle already contains facts")',
        'if stored_facts:\n            raise ValueError("Unmarked cycle already contains facts")\n        if not expected:\n            return CycleBatchResult(self.run_id, self.marker, False)',
        "test_new_cycle_and_exact_retry_have_explicit_mutation_status",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-pending-facts-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/storage/sqlite_cycle_batch.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/storage/test_sqlite_cycle_batch.py",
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
            source = work / "custom_components/heima/v3" / filename
            original = (root / "custom_components/heima/v3" / filename).read_text()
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
