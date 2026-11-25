# INFO-1 — CA4-206 evidence

INFO-1 covers MT0–MT5 in `docs/v3/D2_MICROTASKS.md`. `system/info` is an
administrator query independent of health and active composition. The loaded
fingerprint is captured once in the HA executor; only Info rehashes disk files.
The build record is optional, and the bundle carries its own id without it.

Python tests cover package replacement before restart, cache exclusion, missing
build record, last System commit selection and invalidation count, absent
generation, partial history failure, code-upgrade version exposure and role
rejection. Node tests cover the translated MT0 reason, Info display and panel
bundle mismatch for administrator, resident and guest, with health error taking
priority. The backend spec-coverage checker does not inspect Node tests, so it
reports S3, S4 and S10 as uncovered. S8 awaits §14.1 diagnostics download.

Mutation testing of `read_last_system_manifest` could not collect a baseline:
`mutmut run` failed on the unrelated
`test_active_cycle.py::test_relocated_sensor_uses_new_stream_and_terminals_old_address`
with `ValueError: Targeted Fusion callback needs a staged rule and deadline`
inside the mutmut copy. The source tree's full pytest suite passed. The
changed test files and that failing test were refreshed in `mutants/` before
the retry; the same baseline failure repeated. No mutation result is claimed.
