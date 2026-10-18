"""Targeted semantic mutations of atomic composed configuration writes."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "accept_stale_base",
        "if self.manifest.previous_composed_generation_id != expected_parent:",
        "if False:",
        "failed_composition_leaves_prior_manifest_active",
    ),
    (
        "skip_layer_records",
        "        self._check_referenced_records(connection, insert_new=True)",
        "        pass  # mutant drops layer records",
        "first_composition_is_atomic",
    ),
    (
        "omit_invalidations",
        "        for invalidate in self.invalidations:\n            invalidate(connection)",
        "        pass  # mutant drops owning-layer invalidations",
        "new_composition_reuses_unchanged_layers",
    ),
    (
        "trust_different_staged_fingerprint",
        "            if record.ref != allowed[key]:",
        "            if False:",
        "staged_record_fingerprint_must_match_manifest_ref",
    ),
    (
        "allow_backward_effective_time",
        "        if latest is not None and parse_instant(self.manifest.effective_at) < parse_instant(\n            latest[1]\n        ):",
        "        if False:",
        "cannot_move_effective_cycle_time_backward",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/storage/sqlite_composed_generation.py")
    original = (root / relative).read_text()
    with tempfile.TemporaryDirectory(prefix="heima-v3-composition-mutations-") as directory:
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
            "tests/v3/storage/test_sqlite_composed_generation.py",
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
                "Composition SQL baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit(f"Composition SQL mutation target changed: {name}")
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                [*command, "-k", selected],
                cwd=work,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            if result.returncode == 0:
                raise SystemExit(f"Composition SQL mutant survived: {name}")
            print(f"killed: {name}")
        source.write_text(original)


if __name__ == "__main__":
    main()
