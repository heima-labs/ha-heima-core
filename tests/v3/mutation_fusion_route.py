"""Selected Fusion source-route mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "ignore_selected_source_identity",
        '"source": fact_source_fingerprint(fact.how.source),',
        '"source": None,',
        "route_ignores_values_confidence_time_and_correlation",
    ),
    (
        "include_precedence_fallback",
        "                break",
        "                pass",
        "precedence_tracks_only_selected_source",
    ),
    (
        "ignore_combining_availability",
        "(ref, fact) for ref, fact in zip(rule.inputs, inputs, strict=True) if fact.how.available",
        "(ref, fact) for ref, fact in zip(rule.inputs, inputs, strict=True) if True",
        "combining_routes_sort_by_ref",
    ),
    (
        "keep_declared_combining_order",
        '        selected.sort(key=lambda pair: canonical_json_bytes(_route_entry(*pair)["ref"]))',
        "        pass",
        "combining_routes_sort_by_ref",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/fusion_route.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-fusion-route-mutations-") as directory:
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
            "tests/v3/runtime/test_fusion_route.py",
            "--hypothesis-seed=3145",
            "-x",
            "-q",
        ]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        baseline = subprocess.run(
            command, cwd=work, env=environment, capture_output=True, text=True, check=False
        )
        if baseline.returncode:
            raise SystemExit("Fusion route baseline failed:\n" + baseline.stdout + baseline.stderr)
        original = (root / relative).read_text()
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Fusion route mutation target changed: " + name)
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
