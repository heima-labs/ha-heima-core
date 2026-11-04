# R1a staging error evidence

Scope: `room_staging.py`, `person_staging.py`, `registry_candidate.py` on
`feat/v3-implementation`, following typed-failure commit `312116a2`.

The focused tests in `test_r1a_error_contract.py` assert every produced Room and
Person code/path pair, snapshot failures without an edit-payload path, `params`,
all bound Room and Person stage branches, the nested edit error, registry candidate
own and propagated errors, and HA source-unit errors. Room staging now reports
`None` for a name sourced from the HA snapshot and for a duplicate effective name
without an explicit `display_name` in the edit payload. Canonical JSON failures
from Room identifiers and names are typed at their owning check.

Validation:

- `.venv-v3/bin/python -m pytest -c pytest-v3.ini -q tests/v3`: **4,878 passed**.
- Ruff format/check with `ruff-v3.toml`: **626 files formatted; all checks passed**.
- mypy with `mypy-v3.ini` on `custom_components/heima/v3`: **309 files, no issues**.
- `scripts/v3_code_economy.py --check`: **exit 0**.
- `git diff --check` and `git diff --cached --check`: **exit 0**.

Before each mutation run, `mutants/mutmut-stats.json` was removed. The final Room
run targeted `_identifier`, `_normalized_name`, `presentation_name_key`,
`Room.__post_init__`, and `stage_rooms`: **289 killed, 36 equivalent**. The preceding
run targeted `person_staging._id`, `Person.__post_init__`, `stage_persons`, and
`registry_candidate.stage_registry_candidate`; these functions did not change
afterward: Person **214 killed, 23 equivalent**; Registry **306 killed, 14
equivalent**. Combined: **809 killed, 73 equivalent, 0 surviving**. Each equivalent
diff changes only the log-only `StagingFailure` message or a label used only to
form that message; none changes `code`, `field_path`, `params`, or edit identity.
