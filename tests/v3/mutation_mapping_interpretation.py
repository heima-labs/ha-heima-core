"""Targeted semantic mutations for Layer-2 exact mapping interpretation."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = (
    (
        "coerce_nonstring_raw",
        'if type(raw) is not str:\n            return MappingReadResult(False, None, "invalid_raw_type")',
        "if False:\n            pass",
        "nonstring_raw_input_cannot_be_coerced",
    ),
    (
        "ignore_exact_key",
        "if raw in self.mapping:",
        "if False:",
        "exact_key_takes_precedence",
    ),
    (
        "ignore_no_default",
        "if fallback is NO_DEFAULT:",
        "if False:",
        "no_default_differs_from_an_explicit_null",
    ),
    (
        "forget_invalid_raw_diagnostic",
        'MappingReadResult(False, None, "invalid_raw_type")',
        "MappingReadResult(False, None, None)",
        "nonstring_raw_input_cannot_be_coerced",
    ),
    (
        "skip_static_value_validation",
        "prepared[raw] = freeze_house_fact_value(value)",
        'prepared[raw] = PreparedPayload(value, b"")',
        "invalid_static_value_or_foreign_sentinel",
    ),
    (
        "keep_mutable_mapping",
        "MappingProxyType(prepared)",
        "prepared",
        "mapping_is_detached_and_immutable",
    ),
    (
        "confuse_null_with_no_default",
        "if default is NO_DEFAULT:",
        "if default is None:",
        "no_default_differs_from_an_explicit_null",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/mapping_interpretation.py")
    original = (root / relative).read_text()
    with tempfile.TemporaryDirectory(prefix="heima-mapping-mutations-") as directory:
        work = Path(directory)
        for name in ("custom_components", "tests"):
            shutil.copytree(
                root / name, work / name, ignore=shutil.ignore_patterns("__pycache__")
            )
        shutil.copyfile(root / "pytest-v3.ini", work / "pytest-v3.ini")
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            "pytest-v3.ini",
            "tests/v3/runtime/test_mapping_interpretation.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "HYPOTHESIS_STORAGE_DIRECTORY": str(work / "hypothesis"),
        }
        baseline = subprocess.run(
            command,
            cwd=work,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        if baseline.returncode != 0:
            raise SystemExit(
                "Mapping baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        source = work / relative
        for name, target, replacement, expected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Mapping mutation target changed: " + name)
            source.write_text(original.replace(target, replacement, 1))
            result = subprocess.run(
                [*command, "-k", expected],
                cwd=work,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            if result.returncode != 1 or expected not in result.stdout:
                raise SystemExit(
                    "Mapping mutation survived: "
                    + name
                    + "\n"
                    + result.stdout
                    + result.stderr
                )
            print(name + ": killed by " + expected)
            source.write_text(original)


if __name__ == "__main__":
    main()
