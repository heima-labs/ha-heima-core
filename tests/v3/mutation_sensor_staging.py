"""Targeted mutations of Layer-2 Sensor candidate validation."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "accept_duplicate_read_path",
        "        if read_path in seen_paths:",
        "        if False:",
        "same_readable_path_are_rejected",
    ),
    (
        "forget_prior_read_paths",
        "        seen_paths.add(read_path)",
        "        pass",
        "same_path_in_different_locations",
    ),
    (
        "accept_casa_evidence_as_wrong_scope",
        '    if sensor.where.scope not in ("room", "casa"):',
        '    if sensor.where.scope != "room":',
        "casa_occupancy_evidence_admits",
    ),
    (
        "accept_user_staged_presence_evidence",
        '    if len(parts) >= 2 and parts[:2] == ["presence", "evidence"]:',
        "    if False:",
        "household_person_evidence_is_reserved",
    ),
    (
        "accept_unknown_room",
        "        room_ids=rooms.room_ids,",
        '        room_ids=rooms.room_ids | frozenset({"attic"}),',
        "unknown_room_and_reserved",
    ),
    (
        "accept_duplicate_sensor_id",
        "        if sensor.sensor_id in by_id:",
        "        if False:",
        "sensor_identity_is_unique",
    ),
    (
        "accept_passage_observation",
        '            if matched_opening.type == "passage":',
        "            if False:",
        "related_opening_requires",
    ),
    (
        "accept_out_of_range_reliability",
        "        if not 0 <= self.reliability <= 1:",
        "        if False:",
        "reliability_rejects",
    ),
    (
        "accept_mismatched_spatial_snapshot",
        "    if zones.rooms is not rooms or topology.rooms is not rooms:",
        "    if False:",
        "spatial_candidates_must_share",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/sensor_staging.py")
    original = (root / relative).read_text()
    with tempfile.TemporaryDirectory(prefix="heima-v3-sensor-mutations-") as directory:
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
            "tests/v3/runtime/test_sensor_staging.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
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
                raise SystemExit(f"Sensor mutation target changed: {name}")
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
