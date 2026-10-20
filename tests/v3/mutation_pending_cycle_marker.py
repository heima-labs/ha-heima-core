"""Selected canonical boundary preparation and overflow-input mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "omit_internal_end_position",
        "AppendOrder(marker.cycle_id, completed.max_append_ordinal + 1)",
        "AppendOrder(marker.cycle_id, completed.max_append_ordinal)",
        "real_cycle_marker_has_canonical_bytes",
    ),
    (
        "use_completion_as_loss_start",
        'prepared, "loss_start", completed.input_barrier.when',
        'prepared, "loss_start", marker.completed_at',
        "real_boundaries_are_individual_global_fifo_items",
    ),
    (
        "undercharge_marker",
        'prepared, "encoded", marker.projection().canonical_bytes',
        'prepared, "encoded", b"x"',
        "real_cycle_marker_has_canonical_bytes",
    ),
    (
        "accept_foreign_cycle",
        "if marker.cycle_id != completed.input_barrier.cycle_id:",
        "if False:",
        "marker_rejects_foreign_cycle",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/pending_cycle_marker.py")
    original = (root / relative).read_text()
    with tempfile.TemporaryDirectory(prefix="heima-v3-a2-boundary-mutants-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-c",
            "pytest-v3.ini",
            "-q",
            "tests/v3/runtime/test_pending_cycle_marker.py",
            "--hypothesis-seed=3145",
            "-x",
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
                raise SystemExit(f"Boundary mutation target changed: {name}")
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
