"""List compound Boolean decisions on lines the slice changed (C-09).

Usage: `.venv-v3/bin/python scripts/v3_compound_decisions.py [--base REV]`
Compares the working tree with REV (default HEAD; use the slice base for committed work) and
prints `path:line function conditions expression` for each outermost `and`/`or` expression with
two or more atomic conditions that touches an added line under `custom_components/heima/v3`.
Exit status 1 when one or more are found, so that `v3_gates.sh` shows the list as INFO.
For each listed decision in safety, authority or persistence-integrity logic, C-09 requires
MC/DC pairs as parametrized test rows. The script does not classify the logic.
"""

import ast
import re
import subprocess
import sys
from pathlib import Path

PACKAGE = "custom_components/heima/v3/"
HUNK = re.compile(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@")


def _added_lines(base: str) -> dict[str, set[int]]:
    diff = subprocess.run(
        ["git", "diff", "-U0", base, "--", PACKAGE], capture_output=True, text=True, check=True
    ).stdout.splitlines()
    untracked = subprocess.run(
        ["git", "ls-files", "--others", "--exclude-standard", "--", PACKAGE],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    added: dict[str, set[int]] = {}
    path = ""
    for line in diff:
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else ""
        elif (match := HUNK.match(line)) and path.endswith(".py"):
            start, count = int(match.group(1)), int(match.group(2) or "1")
            added.setdefault(path, set()).update(range(start, start + count))
    for path in untracked:
        if path.endswith(".py"):
            added[path] = set(range(1, len(Path(path).read_text().splitlines()) + 1))
    return added


def _conditions(node: ast.expr) -> int:
    if isinstance(node, ast.BoolOp):
        return sum(_conditions(value) for value in node.values)
    return 1


def _decisions(path: str, lines: set[int]) -> list[str]:
    tree = ast.parse(Path(path).read_text(), filename=path)
    found: list[str] = []

    def visit(node: ast.AST, function: str) -> None:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            function = node.name
        if isinstance(node, ast.BoolOp):
            span = set(range(node.lineno, (node.end_lineno or node.lineno) + 1))
            if span & lines:
                text = " ".join(ast.unparse(node).split())
                found.append(f"{path}:{node.lineno} {function} {_conditions(node)} {text[:100]}")
            return
        for child in ast.iter_child_nodes(node):
            visit(child, function)

    visit(tree, "<module>")
    return found


def main(arguments: list[str]) -> int:
    base = arguments[1] if arguments[:1] == ["--base"] else "HEAD"
    found = [
        entry
        for path, lines in sorted(_added_lines(base).items())
        if Path(path).exists()
        for entry in _decisions(path, lines)
    ]
    for entry in found:
        print(entry)
    print(f"compound decisions on changed lines: {len(found)}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
