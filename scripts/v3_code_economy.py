"""Read-only V3 source, import, evidence, and dead-code inventory."""

from __future__ import annotations

import argparse
import ast
import json
from collections import defaultdict, deque
from pathlib import Path

from vulture import Vulture

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "custom_components/heima/v3"
ENTRY = ROOT / "custom_components/heima/__init__.py"
TESTS = ROOT / "tests/v3"
BASELINE = ROOT / "scripts/v3_code_economy_baseline.json"


def module_name(path: Path) -> str:
    parts = path.relative_to(ROOT).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def imports(path: Path, names: set[str]) -> set[str]:
    tree = ast.parse(path.read_text(), filename=str(path))
    package = (
        module_name(path) if path.name == "__init__.py" else module_name(path).rpartition(".")[0]
    )
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            candidates = (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                parent = package.split(".")
                base = ".".join(parent[: len(parent) - node.level + 1])
                target = ".".join(filter(None, (base, node.module or "")))
            else:
                target = node.module or ""
            candidates = (target, *(f"{target}.{alias.name}" for alias in node.names))
        else:
            continue
        for candidate in candidates:
            if candidate in names:
                found.add(candidate)
    return found


def reachable(starts: set[str], edges: dict[str, set[str]]) -> set[str]:
    seen = set(starts)
    pending = deque(starts)
    while pending:
        for neighbor in edges.get(pending.popleft(), ()):
            if neighbor not in seen:
                seen.add(neighbor)
                pending.append(neighbor)
    return seen


def allowed_type_boundary(relative: str) -> bool:
    if relative.startswith("custom_components/heima/v3/adapters/ha/"):
        return True
    if relative.startswith("custom_components/heima/v3/storage/"):
        name = Path(relative).name
        return name.startswith(("decode_", "read_")) or "codec" in name
    return relative in {
        "custom_components/heima/v3/contracts/canonical_json.py",
        "custom_components/heima/v3/contracts/payloads.py",
        "custom_components/heima/v3/contracts/house_facts.py",
        "custom_components/heima/v3/contracts/numeric_domain.py",
    }


def guards(path: Path) -> list[dict[str, object]]:
    relative = path.relative_to(ROOT).as_posix()
    if allowed_type_boundary(relative):
        return []
    result = []
    for node in ast.walk(ast.parse(path.read_text(), filename=str(path))):
        kind = None
        if isinstance(node, ast.Compare) and any(
            isinstance(op, (ast.Is, ast.IsNot)) for op in node.ops
        ):
            values = [node.left, *node.comparators]
            if any(
                isinstance(value, ast.Call)
                and isinstance(value.func, ast.Name)
                and value.func.id == "type"
                for value in values
            ):
                kind = "exact_type_comparison"
        elif isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call):
            if isinstance(node.exc.func, ast.Name) and node.exc.func.id == "TypeError":
                kind = "raise_TypeError"
        if kind:
            result.append({"path": relative, "line": node.lineno, "kind": kind})
    return result


def lines(paths: set[Path] | list[Path]) -> int:
    return sum(len(path.read_text().splitlines()) for path in paths)


def report() -> dict[str, object]:
    modules = {module_name(path): path for path in sorted(PACKAGE.rglob("*.py"))}
    modules[module_name(ENTRY)] = ENTRY
    names = set(modules)
    edges = {name: imports(path, names) for name, path in modules.items()}
    tests = sorted(TESTS.rglob("test_*.py"))
    test_edges = {module_name(path): imports(path, names) for path in tests}
    production = reachable({module_name(ENTRY)}, edges)
    test_start = set().union(*test_edges.values()) if test_edges else set()
    test_reach = reachable(test_start, edges)
    importers: dict[str, set[str]] = defaultdict(set)
    for owner, targets in edges.items():
        for target in targets:
            if owner != target:
                importers[target].add(owner)
    v3_names = set(modules) - {module_name(ENTRY)}
    no_importer = {
        name for name in v3_names - set(importers) if modules[name].name != "__init__.py"
    }

    def records(selected: set[str]) -> list[dict[str, object]]:
        return [{"module": name, "lines": lines([modules[name]])} for name in sorted(selected)]

    findings = []
    scout = Vulture()
    scout.scavenge([str(PACKAGE)])
    for item in scout.get_unused_code(min_confidence=80):
        findings.append(
            {
                "path": str(Path(item.filename).resolve().relative_to(ROOT)),
                "line": item.first_lineno,
                "name": item.name,
                "kind": item.typ,
                "confidence": item.confidence,
            }
        )
    evidence = [
        path for base in (ROOT / "testing", ROOT / "docs/v3/testing") for path in base.rglob("*.md")
    ]
    source_paths = set(modules.values()) - {ENTRY}
    found_guards = [entry for path in sorted(source_paths) for entry in guards(path)]
    return {
        "guard_count": len(found_guards),
        "guards": found_guards,
        "production_reachable": records(v3_names & production),
        "test_only_reachable": records((v3_names & test_reach) - production),
        "no_production_importer": records(no_importer),
        "no_production_importer_count": len(no_importer),
        "vulture_findings": findings,
        "evidence_files": {
            "count": len(evidence),
            "bytes": sum(p.stat().st_size for p in evidence),
        },
        "lines": {
            "production": lines(source_paths),
            "tests": lines(tests),
            "test_production_ratio": round(lines(tests) / lines(source_paths), 4),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if ratcheted counts grow")
    args = parser.parse_args()
    current = report()
    print(json.dumps(current, indent=2, sort_keys=True))
    if args.check:
        previous = json.loads(BASELINE.read_text())
        return int(
            current["guard_count"] > previous["guard_count"]
            or current["no_production_importer_count"] > previous["no_production_importer_count"]
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
