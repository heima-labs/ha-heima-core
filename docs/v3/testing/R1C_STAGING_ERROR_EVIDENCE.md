# R1c staging error evidence

Scope: `sensor_staging.py`, `sensor_value_contract.py`, `cooking_heat_source_staging.py` on
`feat/v3-implementation`, after the typed-failure commit `312116a2`. Started by Codex
(uncommitted when its quota ran out), finished by Claude.

Source typing: `derive_sensor_value_contract` and `validate_cooking_heat_source_contract` now
raise `StagingFailure` at their checks; the caller passes its payload pointers to the cooking
check (Sensor: `/fact_type`, `/where`, `/mapping`; Fusion temporarily `(None, "/where", None)`,
exact pointers in R2). A numeric Sensor without unit contract is `required` with no path:
numeric Sensors are not authored through a change set.

Tests: `test_r1c_error_contract.py`, 64 cases (codes, paths, params, edit identity, physical
evidence namespaces and identity trackers, core Person and Sun inputs, candidate-level
failures, power evidence, numeric bounds, source-age gate, CA4-154 mapping domain).

Mutation (all functions of the three modules, `mutants/mutmut-stats.json` removed first):
1,116 mutants, **970 killed, 146 surviving**:
- 110 change only the log-only message or a message label;
- 28 are in `_categories` and `_sensor_semantic_fingerprint`, which R1 did not change:
  pre-existing fingerprint/ordering test gaps, out of R1 scope;
- 8 equivalent: three `cast(None, …)` (runtime no-op); `power_evidence_seen = None` for
  `False`; `explicit=None|False` in the duplicate-name key (the 64-character limit is already
  enforced by `SensorDefinition.__post_init__`); a message label in `_identifier`; the `"."`
  check on the Sensor id in physical evidence (unreachable: the id equals a `split(".")` part).

Gates: 4,995 V3 passed; Ruff format/check (`ruff-v3.toml`); mypy (309); economy `--check`;
`git diff --check`.
