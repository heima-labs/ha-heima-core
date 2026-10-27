"""Selected CA4-161 identity mutants in an isolated copied test tree."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MODULE = "custom_components/heima/v3/runtime/semantic_resolver_fingerprints.py"
TEST = "tests/v3/runtime/test_semantic_resolver_fingerprints.py"
MUTATIONS = (
    ("kind_version", "            version,", "            1,"),
    ("exact_binding", "            bindings,", "            [],"),
    (
        "previous_cycle_binding",
        "binding.previous_cycle])",
        "False])",
    ),
    (
        "signal_contract_version",
        'binding_pairs.append(("signal", [contract_id, contract_version]))',
        'binding_pairs.append(("signal", [contract_id, 1]))',
    ),
    (
        "definition_enabled",
        "[definition.resolver_id, definition.enabled, execution_payload]",
        "[definition.resolver_id, True, execution_payload]",
    ),
    (
        "canonical_order",
        "resolved.sort(key=lambda item: item.definition.resolver_id)",
        "resolved.reverse()",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-semantic-fingerprint-") as directory:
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
                "Semantic fingerprint baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Semantic fingerprint mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
