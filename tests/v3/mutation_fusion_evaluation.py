"""Selected generic Fusion evaluation mutations."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from mutation_result import require_behavioral_kill

MUTATIONS = (
    (
        "treat_unavailable_as_votes",
        "(ref, fact) for ref, fact in zip(rule.inputs, inputs, strict=True) if fact.how.available",
        "(ref, fact) for ref, fact in zip(rule.inputs, inputs, strict=True) if True",
        "unanimity_excludes_unavailable",
    ),
    (
        "ignore_unanimity_floor",
        "        if len(considered) < strategy.min_available:",
        "        if False:",
        "unanimity_excludes_unavailable",
    ),
    (
        "use_weakest_dissent",
        "            confidence = max(\n                _available_confidence(fact) for _, fact in considered if not fact.value\n            )",
        "            confidence = min(\n                _available_confidence(fact) for _, fact in considered if not fact.value\n            )",
        "unanimity_excludes_unavailable",
    ),
    (
        "rescale_absolute_threshold",
        "outcome = support >= strategy.threshold",
        "outcome = support >= min(strategy.threshold, total)",
        "weighted_quorum_absolute_bar",
    ),
    (
        "accept_non_boolean_vote",
        "if any(type(fact.value) is not bool for _, fact in considered):",
        "if False:",
        "vote_non_boolean",
    ),
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    relative = Path("custom_components/heima/v3/runtime/fusion_evaluation.py")
    with tempfile.TemporaryDirectory(prefix="heima-v3-fusion-evaluation-mutations-") as directory:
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
            "tests/v3/runtime/test_fusion_evaluation.py",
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
                "Fusion evaluation baseline failed:\n" + baseline.stdout + baseline.stderr
            )
        original = (root / relative).read_text()
        source = work / relative
        for name, target, replacement, selected in MUTATIONS:
            if original.count(target) != 1:
                raise SystemExit("Fusion evaluation mutation target changed: " + name)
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
