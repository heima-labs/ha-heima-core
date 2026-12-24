"""Refresh the non-mutated files of an existing mutmut tree before a run.

mutmut regenerates mutated Python sources when they change, but it copies tests,
resources and ``also_copy`` paths only when ``mutants/`` is first created. A stale
copy makes the no-mutant baseline fail (untranslated notification titles after
RC-5, an old panel test after RC-4). Run this before every ``mutmut run``.
"""

import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MUTANTS = ROOT / "mutants"
_GENERATED = ("__pycache__", "*.pyc", "*.meta", "*.spans")


def _rsync(source: Path, target: Path, *, delete: bool, skip_python: bool) -> None:
    command = ["rsync", "-a", "--checksum"]
    if delete:
        command.append("--delete")
    for pattern in _GENERATED + (("*.py",) if skip_python else ()):
        command += ["--exclude", pattern]
    if source.is_dir():
        target.mkdir(parents=True, exist_ok=True)
        command += [f"{source}/", f"{target}/"]
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        command += [str(source), str(target)]
    subprocess.run(command, check=True)


def main() -> int:
    if not MUTANTS.is_dir():
        print("No mutants/ tree: mutmut creates a fresh copy on its first run.")
        return 0
    config = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["mutmut"]
    # Tests are never mutated: mirror them exactly, removed tests included.
    _rsync(ROOT / "tests", MUTANTS / "tests", delete=True, skip_python=False)
    for name in config["source_paths"]:
        source = ROOT / name
        if source.is_dir():
            # mutmut owns the mutated .py files; refresh only the data files.
            _rsync(source, MUTANTS / name, delete=False, skip_python=True)
    for name in [*config.get("also_copy", ()), "pyproject.toml"]:
        source = ROOT / name
        if source.exists():
            _rsync(source, MUTANTS / name, delete=False, skip_python=False)
    print("mutants/ refreshed: tests, source data files and also_copy paths.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
