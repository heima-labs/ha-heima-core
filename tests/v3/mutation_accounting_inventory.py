"""Selected continuity-loss inventory semantic mutant."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/storage/accounting_inventory.py")
    original = (root / relative).read_text()
    target = 'if resolution.item.kind == "loss" and resolution.outcome == "loss_declared":'
    replacement = (
        'if resolution.item.kind in ("continuity", "loss") '
        'and resolution.outcome == "loss_declared":'
    )
    if original.count(target) != 1:
        raise SystemExit("Accounting inventory mutation target changed")
    with tempfile.TemporaryDirectory(prefix="heima-accounting-inventory-mutant-") as directory:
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
            "tests/v3/storage/test_accounting_inventory.py",
            "-k",
            "evicted_continuity_boundary_settles_only_with_durable_loss_receipt",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode != 0:
            raise SystemExit("Accounting inventory baseline failed:\n" + baseline.stdout)
        (work / relative).write_text(original.replace(target, replacement, 1))
        mutated = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if mutated.returncode != 1 or "evicted_continuity_boundary" not in mutated.stdout:
            raise SystemExit("Accounting inventory mutant survived:\n" + mutated.stdout)
        print("continuity_loss_forbidden: killed")


if __name__ == "__main__":
    main()
