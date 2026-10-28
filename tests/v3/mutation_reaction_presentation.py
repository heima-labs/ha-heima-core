"""Selected isolated stable Reaction presentation mutants."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "drop_subject_identity",
        "return presentation_name_key(label, explicit=False), subject.key",
        'return presentation_name_key(label, explicit=False), ("casa",)',
        "locale_and_location",
    ),
    (
        "use_english_for_all_locales",
        "presentation_name_key(subject_effective_name, explicit=False)\n    label = labels[locale][descriptor_id]",
        'presentation_name_key(subject_effective_name, explicit=False)\n    label = labels["en"][descriptor_id]',
        "effective_subject_rename",
    ),
    (
        "ignore_explicit_name",
        "if display_name is not None:",
        "if False:",
        "explicit_name",
    ),
    (
        "freeze_live_subject_name",
        'return f"{label} · {subject_effective_name.strip()}"',
        'return f"{label} · Living room"',
        "effective_subject_rename",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/reaction_presentation.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-reaction-presentation-") as directory:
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
            "tests/v3/runtime/test_reaction_presentation.py",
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
                "Reaction presentation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / relative
        original = source.read_text()
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Reaction presentation mutation target changed: " + name)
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
