"""Selected isolated mutants for normalized physical observation edges."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "duplicate_edge",
        "if current.facets == observation.observed_facets:",
        "if False and current.facets == observation.observed_facets:",
        "test_baseline_duplicate_and_changed_edge_share_one_process_epoch",
    ),
    (
        "no_epoch_break",
        "self._channels.pop((actuator_id, controlled_channel), None)",
        "self._channels.get((actuator_id, controlled_channel))",
        "test_availability_gap_starts_fresh_baseline_without_edge",
    ),
    (
        "unverified_manual_proof",
        '"manual": frozenset({"direct_authenticated_command", "approved_physical_control"}),',
        '"manual": frozenset({"direct_authenticated_command", "approved_physical_control", "none"}),',
        "test_origin_requires_corresponding_closed_proof",
    ),
    (
        "revision_not_advanced",
        "current.revision += 1",
        "current.revision += 0",
        "test_only_changes_generate_edges_and_revision_is_strict",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-edge-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / "custom_components/heima/v3/runtime/actuator_observation_edge.py"
        original = source.read_text()
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-c",
            "pytest-v3.ini",
            "tests/v3/runtime/test_actuator_observation_edge.py",
            "--hypothesis-seed=3145",
            "-x",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True
        )
        if baseline.returncode:
            raise SystemExit("Mutation baseline failed:\n" + baseline.stdout + baseline.stderr)
        for name, old, new, expected_test in MUTATIONS:
            if original.count(old) != 1:
                raise SystemExit("Mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or expected_test not in result.stdout:
                raise SystemExit("Mutant survived: " + name + "\n" + result.stdout + result.stderr)
            print(name + ": killed by " + expected_test)
        source.write_text(original)


if __name__ == "__main__":
    main()
