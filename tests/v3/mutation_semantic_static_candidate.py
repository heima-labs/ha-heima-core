"""Selected semantic static composition mutants in an isolated copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MODULE = "custom_components/heima/v3/runtime/semantic_static_candidate.py"
TEST = "tests/v3/runtime/test_semantic_static_candidate.py"
MUTATIONS = (
    ("duplicate_id", "if definition.resolver_id in seen_ids:", "if False:"),
    (
        "room_nodes",
        "+ staged_room.dag.ordered_nodes",
        "+ ()",
    ),
    ("activity_nodes", "+ staged_activity.nodes", "+ ()"),
    (
        "optional_route",
        "routes = stage_semantic_signal_routes(indirect_contracts, consumers)",
        "routes = stage_semantic_signal_routes(indirect_contracts, ())",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-semantic-static-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(
                root / name, work / name, ignore=shutil.ignore_patterns("__pycache__")
            )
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
            command,
            cwd=work,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        if baseline.returncode:
            raise SystemExit(
                "Semantic static baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Semantic static mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command,
                cwd=work,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
