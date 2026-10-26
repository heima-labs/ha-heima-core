"""Selected Layer-4 casa transition declaration mutants in an isolated copy."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MODULE = "custom_components/heima/v3/runtime/semantic_transition_event_declarations.py"
TEST = "tests/v3/runtime/test_semantic_transition_event_declarations.py"
MUTATIONS = (
    ("casa_only", "if self.state_output.where != _CASA:", "if False:"),
    ("reviewed_outputs", "if self.state_output.fact_type not in _EPISODES_BY_STATE:", "if False:"),
    (
        "resolver_kind",
        "if self.resolver_kind_id != _RESOLVER_KIND_BY_STATE[self.state_output.fact_type]:",
        "if False:",
    ),
    ("duplicate_adapter", "if output.fact_type in seen:", "if False:"),
    (
        "preserve_owner",
        "EventProducerDeclaration(episode, _CASA, output.owner_id)",
        "EventProducerDeclaration(episode, _CASA, 'wrong.owner')",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-semantic-events-") as directory:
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
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Semantic transition mutation target changed: " + name)
            baseline = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            if baseline.returncode:
                raise SystemExit(
                    "Semantic transition baseline failed:\n" + baseline.stdout + baseline.stderr
                )
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
