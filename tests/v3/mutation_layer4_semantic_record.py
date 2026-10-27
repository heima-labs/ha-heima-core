"""Check Layer-4 archive identity and full definition retention."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MODULE = "custom_components/heima/v3/storage/sqlite_composed_generation.py"
TEST = "tests/v3/storage/test_layer4_semantic_record.py"
MUTATIONS = (
    (
        "skip_generation_digest",
        "if (\n        sha256(canonical_json_bytes(fingerprint_payload)).hexdigest()\n        != candidate.generation_fingerprint\n    ):",
        "if False:",
    ),
    (
        "archive_only_fingerprints",
        "encoded = canonical_json_bytes(candidate.resolved_definitions)",
        "encoded = canonical_json_bytes(fingerprint_payload)",
    ),
    (
        "allow_empty_id",
        "if type(generation_id) is not str or not generation_id:",
        "if False:",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-layer4-record-") as directory:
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
                "Layer-4 record baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Layer-4 record mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
