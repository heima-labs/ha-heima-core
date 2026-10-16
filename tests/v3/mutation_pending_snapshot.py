"""Pending snapshot revision/immutability semantic mutation supplements."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "snapshot_frozen",
        "@dataclass(frozen=True, slots=True, init=False)\nclass PendingFactSnapshot:",
        "@dataclass(frozen=False, slots=True, init=False)\nclass PendingFactSnapshot:",
        "test_snapshot_is_factory_only_frozen_slotted_and_shares_prepared_objects",
    ),
    (
        "snapshot_slots",
        "@dataclass(frozen=True, slots=True, init=False)\nclass PendingFactSnapshot:",
        "@dataclass(frozen=True, slots=False, init=False)\nclass PendingFactSnapshot:",
        "test_snapshot_is_factory_only_frozen_slotted_and_shares_prepared_objects",
    ),
    (
        "omit_invalidation_2",
        "self._capacity = capacity_bytes\n        self._revision = object()",
        "self._capacity = capacity_bytes",
        "test_every_successful_mutation_rejects_previous_decision",
    ),
    (
        "omit_invalidation_3",
        "self._last = (order, item.fact.when)\n        self._revision = object()",
        "self._last = (order, item.fact.when)",
        "test_every_successful_mutation_rejects_previous_decision",
    ),
    (
        "omit_invalidation_4",
        "self._active = lease\n        self._revision = object()",
        "self._active = lease",
        "test_every_successful_mutation_rejects_previous_decision",
    ),
    (
        "omit_invalidation_5",
        "self._require_lease(lease)\n        self._active = None\n        self._revision = object()",
        "self._require_lease(lease)\n        self._active = None",
        "test_every_successful_mutation_rejects_previous_decision",
    ),
    (
        "omit_invalidation_6",
        "self._bytes -= retained.byte_size\n        self._active = None\n        self._revision = object()",
        "self._bytes -= retained.byte_size\n        self._active = None",
        "test_every_successful_mutation_rejects_previous_decision",
    ),
    (
        "foreign_snapshot",
        "if view._revision is not self._revision:",
        "if False:",
        "test_identical_foreign_queue_snapshot_cannot_authorize_a_decision",
    ),
    (
        "snapshot_recounts_zero",
        'object.__setattr__(view, "queued_bytes", self._bytes)',
        'object.__setattr__(view, "queued_bytes", 0)',
        "test_snapshot_is_factory_only_frozen_slotted_and_shares_prepared_objects",
    ),
    (
        "snapshot_loses_high_water",
        'object.__setattr__(view, "last_accepted", self._last)',
        'object.__setattr__(view, "last_accepted", None)',
        "test_empty_and_drained_snapshots_preserve_high_water_and_original_view",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-pending-facts-mutations-") as directory:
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
            "tests/v3/runtime/test_pending_snapshot.py",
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
        for name, target, replacement, expected in MUTATIONS:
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


if __name__ == "__main__":
    main()
