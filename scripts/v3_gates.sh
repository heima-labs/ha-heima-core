#!/usr/bin/env bash
# Run the V3 slice gates and print one line per gate plus the output of failed gates only.
# Usage: bash scripts/v3_gates.sh [--coverage-gate] [CA4-<n> ...]
#   CA4 ids enable the spec coverage check (CA4-185). Uncovered scenarios are reported as INFO;
#   with --coverage-gate (from phase S3 on) they fail the run.
# Run from the implementation worktree root. Exit status is non-zero if any gate fails.
# Fast blocking gates run first; pytest is skipped while one of them fails.
set -uo pipefail

PY=.venv-v3/bin/python
RUFF=.venv-v3/bin/ruff
SPEC_ROOT=../ha-heima-component-v3-planning
LOG_DIR=$(mktemp -d)
failed=0
coverage_gate=0
if [ "${1:-}" = "--coverage-gate" ]; then
  coverage_gate=1
  shift
fi

# gate <name> <blocking:1|0> <command...>
gate() {
  local name=$1 blocking=$2
  shift 2
  local log="$LOG_DIR/$name.log"
  if "$@" >"$log" 2>&1; then
    case $name in
      pytest | ruff-* | mypy) echo "PASS  $name  $(tail -1 "$log" | cut -c1-120)" ;;
      *) echo "PASS  $name" ;;
    esac
  elif [ "$blocking" = 1 ]; then
    echo "FAIL  $name"
    tail -40 "$log" | sed 's/^/      /'
    failed=1
  else
    echo "INFO  $name"
    tail -40 "$log" | sed 's/^/      /'
  fi
}

gate ruff-format 1 "$RUFF" format --check --config ruff-v3.toml custom_components/heima/v3 tests/v3 scripts/v3_audit_offline.py
gate ruff-check 1 "$RUFF" check --config ruff-v3.toml custom_components/heima/v3 tests/v3 scripts/v3_audit_offline.py
gate mypy 1 "$PY" -m mypy --config-file mypy-v3.ini --explicit-package-bases custom_components/heima/v3 scripts/v3_audit_offline.py
gate economy 1 "$PY" scripts/v3_code_economy.py --check
gate diff-check 1 git diff --check
# The full suite is the slow gate: run it only when the fast blocking gates pass, so a lint or
# type fix does not repeat it.
if [ "$failed" = 0 ]; then
  gate pytest 1 "$PY" -m pytest -c pytest-v3.ini -q tests/v3
else
  echo "SKIP  pytest  (fix the failed gates above, then rerun)"
fi
gate compound-decisions 0 "$PY" scripts/v3_compound_decisions.py
if [ "$#" -gt 0 ]; then
  gate spec-coverage "$coverage_gate" "$PY" scripts/check_v3_specs.py --coverage "$@" --spec-root "$SPEC_ROOT"
fi

rm -rf "$LOG_DIR"
exit "$failed"
