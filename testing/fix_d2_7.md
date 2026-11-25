# FIX-D2-7 mutation limitation

`_classification` is the changed backend function under C-08. The mutmut run
targeted `custom_components.heima.v3.runtime.form_schema.x__classification*`
after refreshing `mutants/tests/v3/runtime/test_form_schema.py`. Its baseline
stopped before mutation statistics on the unrelated
`test_relocated_sensor_uses_new_stream_and_terminals_old_address` with
`ValueError: Targeted Fusion callback needs a staged rule and deadline`.
Refreshing `mutants/tests/v3/adapters/ha/test_active_cycle.py` and retrying
produced the same failure. No mutation score or survivor claim is made.

Focused form-schema tests: 9 passed; focused Node renderer tests: 17 passed.
`npm test`: 71 passed; `npm run build` passed. Full CA4-198 V3 gate:
5,923 passed, one skipped; Ruff, mypy, economy and diff check passed.
