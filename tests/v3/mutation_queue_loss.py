"""Canonical queue-loss and invalidation semantic mutation supplements."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "LossStreamBinding_frozen",
        "@dataclass(frozen=True, slots=True)\nclass LossStreamBinding:",
        "@dataclass(frozen=False, slots=True)\nclass LossStreamBinding:",
        "test_global_reserve_covers_maximum_numeric_positions_and_projections_are_immutable",
    ),
    (
        "LossStreamBinding_slots",
        "@dataclass(frozen=True, slots=True)\nclass LossStreamBinding:",
        "@dataclass(frozen=True, slots=False)\nclass LossStreamBinding:",
        "test_global_reserve_covers_maximum_numeric_positions_and_projections_are_immutable",
    ),
    (
        "StreamQueueLoss_frozen",
        "@dataclass(frozen=True, slots=True)\nclass StreamQueueLoss:",
        "@dataclass(frozen=False, slots=True)\nclass StreamQueueLoss:",
        "test_global_reserve_covers_maximum_numeric_positions_and_projections_are_immutable",
    ),
    (
        "StreamQueueLoss_slots",
        "@dataclass(frozen=True, slots=True)\nclass StreamQueueLoss:",
        "@dataclass(frozen=True, slots=False)\nclass StreamQueueLoss:",
        "test_global_reserve_covers_maximum_numeric_positions_and_projections_are_immutable",
    ),
    (
        "GlobalQueueLoss_frozen",
        "@dataclass(frozen=True, slots=True)\nclass GlobalQueueLoss:",
        "@dataclass(frozen=False, slots=True)\nclass GlobalQueueLoss:",
        "test_global_reserve_covers_maximum_numeric_positions_and_projections_are_immutable",
    ),
    (
        "GlobalQueueLoss_slots",
        "@dataclass(frozen=True, slots=True)\nclass GlobalQueueLoss:",
        "@dataclass(frozen=True, slots=False)\nclass GlobalQueueLoss:",
        "test_global_reserve_covers_maximum_numeric_positions_and_projections_are_immutable",
    ),
    (
        "global_reserve_removed",
        "GLOBAL_LOSS_RESERVE_BYTES = MAX_PAYLOAD_BYTES",
        "GLOBAL_LOSS_RESERVE_BYTES = 0",
        "test_global_reserve_covers_maximum_numeric_positions_and_projections_are_immutable",
    ),
    (
        "staging_uses_short_fake_instant",
        '_REF_CHECK_INSTANT = EvidenceInstant("9999-12-31T23:59:59.999999+00:00")',
        '_REF_CHECK_INSTANT = EvidenceInstant("")',
        "test_full_stream_marker_byte_boundary_is_proved_at_staging",
    ),
    (
        "ignore_replaced_stream_losses",
        "for loss in replaced_losses:",
        "for loss in ():",
        "test_global_open_preserves_earlier_replaced_losses_and_distinct_invalidation",
    ),
    (
        "ordinary_loss_advances_invalidation",
        "marker.invalidated_at,\n        marker.invalidation_order,",
        "last,\n        marker.invalidation_order,",
        "test_global_extension_keeps_invalidation_even_for_a_later_ordinary_loss",
    ),
    (
        "advance_resets_historical_loss",
        "return GlobalQueueLoss(marker.first_lost_at, marker.last_lost_at, when, order)",
        "return GlobalQueueLoss(when, when, when, order)",
        "test_invalidation_order_and_cycle_time_boundaries",
    ),
    (
        "merge_forgets_earliest_loss",
        "min(left.first_lost_at, right.first_lost_at)",
        "max(left.first_lost_at, right.first_lost_at)",
        "test_stream_loss_merge_table",
    ),
    (
        "allow_stream_aliases",
        "if previous_ref is not None and previous_ref != binding.stream_ref:",
        "if False:",
        "test_staged_binding_bijection_table",
    ),
    (
        "inventory_forgets_location",
        "stream = (binding.kind, binding.fact_type, binding.where)",
        "stream = (binding.kind, binding.fact_type, None)",
        "test_staged_binding_bijection_table",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-queue-loss-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/runtime/queue_loss.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/runtime/test_queue_loss.py",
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
                "Queue-loss mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Queue-loss mutation target changed: " + name)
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
                    "Queue-loss mutation not killed as expected: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
        source.write_text(original)


if __name__ == "__main__":
    main()
