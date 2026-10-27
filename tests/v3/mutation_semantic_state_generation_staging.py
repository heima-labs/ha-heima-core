"""Selected exact-inventory and fence mutants in an isolated checkout."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MODULE = "custom_components/heima/v3/runtime/semantic_state_generation_staging.py"
TEST = "tests/v3/runtime/test_semantic_state_generation_staging.py"
MUTATIONS = (
    (
        "layer2_generation_id",
        "if manifest.layers[0].generation_id != layer2.generation_id:",
        "if False:",
    ),
    (
        "layer2_fingerprint",
        "if manifest.layers[0].definition_fingerprint != layer2.definition_fingerprint:",
        "if False:",
    ),
    (
        "layer4_fingerprint",
        "if manifest.layers[2].definition_fingerprint != semantic_generation_fingerprint:",
        "if False:",
    ),
    (
        "resolver_set",
        "if resolver_execution_fingerprints.keys() != resolver_ids:",
        "if False:",
    ),
    (
        "semantic_provenance",
        '"semantic_resolver",\n                node.resolver_id,',
        '"system",\n                node.resolver_id,',
    ),
    (
        "transition_events",
        "events = casa_transition_event_declarations(semantic.transition_adapters)",
        "events = ()",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-semantic-gen-") as directory:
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
                "Semantic generation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Semantic generation mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
