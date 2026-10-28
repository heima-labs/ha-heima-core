"""Selected isolated CA4-164 resource-validation mutants."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "skip_italian_locale",
        'SHIPPED_REACTION_LOCALES = ("en", "it")',
        'SHIPPED_REACTION_LOCALES = ("en",)',
        "invalid_resource_table",
    ),
    (
        "accept_empty_label",
        "not label.strip()",
        "False",
        "invalid_resource_table",
    ),
    (
        "accept_colliding_labels",
        "if normalized in seen:",
        "if False:",
        "invalid_resource_table",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/reaction_descriptor_labels.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-reaction-labels-") as directory:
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
            "tests/v3/runtime/test_reaction_descriptor_labels.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit(
                "Reaction label mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / relative
        original = source.read_text()
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Reaction label mutation target changed: " + name)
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
            print("killed: " + name)
            source.write_text(original)


if __name__ == "__main__":
    main()
