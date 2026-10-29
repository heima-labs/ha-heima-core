# I1 authorization and apply integrity mutation review — 2026-10-29

Scope: HA websocket `require_admin` wrapping of `objects/list|get`,
`change_set/validate_edit|preview|apply`; the first-install base comparison;
and the reviewed impact fingerprint at staging and inside the SQL transaction.
`session` is intentionally available to any authenticated HA user. The I1 live
lab already proved the real HA wrapper rejects a non-admin before Layer 0.

The mutmut runner previously omitted `scripts/` and the HA integration entry
point from its copied tree, so collection failed. `pyproject.toml` now copies
both. Mutants were run with `.venv-v3/bin/mutmut run --max-children 2` and the
function names below (the command's final arguments select the mutants).

| Scope | Result | Resolution |
|---|---|---|
| Five admin command wrappers, six mutants replacing their wrapped handler with `None` | 6 killed | Existing non-admin and admin query tests, plus the new admin apply behavior test. |
| `runtime.composed_impact.x_validate_composed_impact_confirmation__mutmut_*` | 40 generated, 27 killed, 13 survived | Twelve survivors only change exception text. One changes an internal `str | None` type guard; it is equivalent for valid typed callers under P-12. Base equality, canonical preview and reviewed fingerprint mutations were killed. |
| `storage.sqlite_composed_generation.xǁConfirmedComposedGenerationWriteǁ__post_init__` and `__call__` | 43 generated, 38 killed, 5 survived | A real survivor changed base-or-layer mismatch to base-and-layer mismatch. The new test with the same layer refs and a different manifest base kills it. The remaining five change only exception text or SQLite keyword case. |
| `adapters.ha.startup.xǁHAStartupRuntimeǁcommit_first_start`, relevant base, review, retry and completed-cancellation mutations | All relevant non-equivalent mutants killed | New tests bind actor, operation id, change-set digest, exact retry and completed cancellation. Its remaining mutants change exception text or pass `None` as reviewed fingerprint after the empty I1 impact has already passed review; the latter is equivalent for I1. |
| `adapters.ha.apply_websocket.x_register_apply_websocket`, relevant role and review/replay/commit argument mutations | All relevant non-equivalent mutants killed | New tests exercise admin success, invalid fingerprint input, exact retry and exact arguments to commit. |

The broader `register_apply_websocket` and `commit_first_start` runs also
produced survivors in error-message text, command-schema spelling,
`not_ready`/staging error branches and writer failure branches. Those are not
the specified role/base/fingerprint decisions. This record does not claim a
mutation score or coverage of those other branches.

The focused regression tests and full V3 suite passed (4,498 tests, seed 3145);
Ruff and mypy passed on 277 source files. The test-only-reachable module count
is 115 → 115 (`scripts/v3_code_economy.py`).
