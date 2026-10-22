"""Selected target coalescing and atomic checkpoint mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "runtime/recovery_targets.py",
        "discard_touched_facet",
        "            by_facet.update((facet.facet, facet) for facet in update.facets)\n",
        "            by_facet.update(())\n",
    ),
    (
        "runtime/recovery_targets.py",
        "allow_oversized_channel",
        '        if len(canonical_json_bytes({"snapshot": merged})) > MAX_PAYLOAD_BYTES:\n',
        "        if False:\n",
    ),
    (
        "storage/sqlite_recovery_checkpoint.py",
        "skip_target_partition_write",
        '        if self.targets is not None:\n            connection.execute("DELETE FROM recovery_checkpoint_targets_v1").close()\n',
        '        if False:\n            connection.execute("DELETE FROM recovery_checkpoint_targets_v1").close()\n',
    ),
    (
        "storage/sqlite_recovery_checkpoint.py",
        "accept_changed_replay",
        "                    if old_targets != expected_targets:\n",
        "                    if False:\n",
    ),
    (
        "storage/recovery_checkpoint_owner.py",
        "ignore_target_dirty",
        "            or self._current_targets != self._committed_targets\n",
        "            or False\n",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="heima-recovery-target-mutations-") as directory:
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
            "tests/v3/runtime/test_recovery_targets.py",
            "tests/v3/storage/test_sqlite_recovery_targets.py",
            "-q",
            "-x",
            "--hypothesis-seed=3145",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True
        )
        if baseline.returncode != 0:
            raise SystemExit(
                "Recovery targets baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        for filename, name, old, new in MUTATIONS:
            source = work / "custom_components/heima/v3" / filename
            original = source.read_text()
            if original.count(old) != 1:
                raise SystemExit("Recovery target mutation target changed: " + name)
            source.write_text(original.replace(old, new, 1))
            result = subprocess.run(
                command, cwd=work, env=environment, capture_output=True, text=True
            )
            if result.returncode != 1 or "FAILED" not in result.stdout:
                raise SystemExit(
                    "Recovery target mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed")
            source.write_text(original)


if __name__ == "__main__":
    main()
