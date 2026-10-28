"""Check that stored semantic archives reject changed bytes and identities."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MODULE = "custom_components/heima/v3/storage/read_composed_generation.py"
TEST = "tests/v3/storage/test_read_composed_generation.py"
MUTATIONS = (
    (
        "skip_archive_digest",
        "if sha256(canonical_json_bytes(definitions)).hexdigest() != digest:",
        "if False:",
    ),
    (
        "skip_generation_identity",
        "if sha256(canonical_json_bytes(identities)).hexdigest() != ref.definition_fingerprint:",
        "if False:",
    ),
    (
        "skip_archive_verification",
        "_verify_layer4_archive(stored[1], ref)",
        "pass",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-layer4-read-") as directory:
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
                "Layer-4 archive baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, target, replacement in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Layer-4 archive mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True, check=False
            )
            require_behavioral_kill(result, name)
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
