# I7f-r typed Formula compiler failure

- Planning HEAD: `e50b720e`; implementation base: `b756854c`.
- Regression: physical-evidence configuration with empty `bindings` raises
  `required` at `/configuration/bindings`, with empty params and the
  `layer2` / `fusion_rule` / `physical` identity. On the base code, this test
  failed because staging returned `invalid_value`.
- Focused checks: physical-evidence success, new compiler failure, and
  hysteresis `exit_threshold="4"` rejection all passed (3 tests).
- Full gates: 5,657 V3 tests passed; Ruff format/check, mypy (323 files),
  code economy, and diff check passed. CA4-195 coverage reports only S9,
  S10 and S12 uncovered. S9, S10 and S12 belong to the existing out-of-scope
  features; this correction adds no CA4 scenario.
- First full gate run had two panel payload test failures because Node was
  absent from PATH. Both IDs passed when rerun with installed Node 22, and
  the full gate rerun passed with that PATH. No mutmut run (C-08 typed staging
  errors use table checks).
- No home deployment, spec question, or new implementation decision.
