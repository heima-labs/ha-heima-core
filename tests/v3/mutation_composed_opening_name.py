"""Isolated stable-reference Opening collision mutants."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "ignore_collision",
        "custom_components/heima/v3/runtime/topology_staging.py",
        "                if name_ref in composed_name_refs:",
        "                if False:",
        "same_translated_prefix",
    ),
    (
        "ignore_orientation",
        "custom_components/heima/v3/runtime/opening_presentation.py",
        '"east": "East",',
        '"east": "North",',
        "orientation_changes",
    ),
    (
        "ignore_room",
        "custom_components/heima/v3/runtime/topology_staging.py",
        "name_ref = (locale, prefix, room_id)",
        'name_ref = (locale, prefix, "all")',
        "same_composed_opening_ref",
    ),
    (
        "omit_italian_collision",
        "custom_components/heima/v3/runtime/opening_presentation.py",
        'SHIPPED_OPENING_LOCALES: tuple[OpeningLocale, ...] = ("en", "it")',
        'SHIPPED_OPENING_LOCALES: tuple[OpeningLocale, ...] = ("en",)',
        "explicit_name_collides",
    ),
    (
        "render_room_id",
        "custom_components/heima/v3/runtime/opening_presentation.py",
        "room_name = live_area_names[room.ha_area_id].strip()",
        "room_name = room.room_id",
        "north_window_renders",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-v3-opening-names-") as directory:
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
            "tests/v3/runtime/test_topology_staging.py",
            "tests/v3/runtime/test_opening_presentation.py",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit(
                "Opening mutation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for name, module, target, replacement, selected in MUTATIONS:
            source = work / module
            original = source.read_text()
            if original.count(target) != 1:
                raise SystemExit("Opening mutation target changed: " + name)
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
