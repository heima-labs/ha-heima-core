"""Selected channel projection mutants in an isolated copied test tree."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MODULE = "custom_components/heima/v3/runtime/actuator_channel_state_projection.py"
TEST = "tests/v3/runtime/test_actuator_channel_state_projection.py"
MUTATIONS = (
    ("manual_only_join", 'edge.edge_id if edge.origin == "manual" else None', "edge.edge_id"),
    ("changed_facets", '"changed_facets": list(changed),', '"changed_facets": [],'),
    (
        "edge_instant",
        "ChannelStateProjection(claim, edge.when, value, True)",
        'ChannelStateProjection(claim, EvidenceInstant("2026-10-27T12:00:00.000000+00:00"), value, True)',
    ),
    (
        "unavailability",
        "ChannelStateProjection(claim, when, None, False)",
        "ChannelStateProjection(claim, when, None, True)",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-channel-projection-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(root / name, work / name, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        source = work / MODULE
        original = (root / MODULE).read_text()
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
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
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit(
                "Channel projection baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Channel projection mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
