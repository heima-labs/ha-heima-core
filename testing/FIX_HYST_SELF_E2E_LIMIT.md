# FIX-HYST-SELF e2e limit

`npm run e2e` could not start Playwright's local server in the sandbox:
`Error: listen EPERM: operation not permitted 127.0.0.1`.
The requested unsandboxed retry was rejected by automatic approval review
with `approval request failed`. No e2e result is claimed for this slice.

The Node suite passed 366 tests. The V3 gate passed 6,664 Python tests with
two skips, plus Ruff, mypy, economy and diff checks. The panel bundle was built.
